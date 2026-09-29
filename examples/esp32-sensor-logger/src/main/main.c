/**
 * @file main.c
 * @brief ESP32 sensor logger firmware entry point.
 *
 * Creates two FreeRTOS tasks:
 *   - sensor_acquisition_task (100 Hz): reads IMU + encoder + battery,
 *     validates and enqueues each SensorPacket.
 *   - uart_tx_task: drains the ring buffer and transmits over UART0.
 *
 * @implements DD_009, DD_010
 */
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/uart.h"
#include "esp_log.h"
#include "packet.h"
#include "validation.h"
#include "ringbuf.h"
#include "hal_imu.h"
#include "hal_encoder.h"
#include "hal_battery.h"

/* ── Configuration ────────────────────────────────────────────────────────── */

#define SAMPLE_RATE_HZ       100U
#define SAMPLE_PERIOD_MS     (1000U / SAMPLE_RATE_HZ)   /* 10 ms */
#define BATTERY_DIVIDER      100U                        /* 1 Hz = 100 / 100 Hz */

#define RING_BUF_CAPACITY    64U    /* must be power of two */
#define UART_PORT            UART_NUM_0
#define UART_BAUD_RATE       921600U
#define UART_TX_PIN          1
#define UART_RX_PIN          3

static const char *TAG = "sensor-logger";

/* ── Shared ring buffer ──────────────────────────────────────────────────── */

static SensorPacket _ring_storage[RING_BUF_CAPACITY];
static RingBuf      g_ring;

/* ── Tasks ───────────────────────────────────────────────────────────────── */

/**
 * Sensor acquisition task (DD_009).
 * Runs at SAMPLE_RATE_HZ. Samples all sensors, assembles SensorPacket,
 * validates, and writes to the shared ring buffer.
 */
static void sensor_acquisition_task(void *arg)
{
    (void)arg;

    static uint16_t sequence     = 0U;
    static uint32_t battery_tick = 0U;
    static uint16_t battery_mv   = 3700U;  /* last good value */

    TickType_t last_wake = xTaskGetTickCount();

    while (true) {
        vTaskDelayUntil(&last_wake, pdMS_TO_TICKS(SAMPLE_PERIOD_MS));

        /* Sample battery only at 1 Hz to reduce ADC contention */
        if ((battery_tick % BATTERY_DIVIDER) == 0U) {
            uint16_t mv;
            if (hal_battery_read_mv(&mv) == 0) {
                battery_mv = mv;
            }
        }
        battery_tick++;

        HalImuSample imu;
        if (hal_imu_read(&imu) != 0) {
            ESP_LOGW(TAG, "IMU read failed");
            continue;
        }

        int32_t encoder = 0;
        (void)hal_encoder_read(&encoder);

        SensorPacket pkt;
        pkt.magic      = PACKET_MAGIC;
        pkt.version    = PACKET_VERSION;
        pkt.sequence   = sequence++;
        pkt.timestamp  = (uint32_t)(xTaskGetTickCount() * portTICK_PERIOD_MS);
        pkt.accel_x    = imu.accel_x;
        pkt.accel_y    = imu.accel_y;
        pkt.accel_z    = imu.accel_z;
        pkt.gyro_x     = imu.gyro_x;
        pkt.gyro_y     = imu.gyro_y;
        pkt.gyro_z     = imu.gyro_z;
        pkt.encoder    = encoder;
        pkt.battery_mv = battery_mv;
        pkt.crc16      = 0U;

        ValidationResult vr = validation_check_packet(&pkt);
        if (vr != VAL_OK) {
            ESP_LOGW(TAG, "Packet discarded: validation error %d", (int)vr);
            continue;
        }

        if (!ringbuf_write(&g_ring, &pkt)) {
            ESP_LOGW(TAG, "Ring buffer full — packet dropped (seq=%u)", pkt.sequence);
        }
    }
}

/**
 * UART transmit task (DD_010).
 * Drains ring buffer and sends each packet as a PACKET_WIRE_SIZE-byte frame.
 */
static void uart_tx_task(void *arg)
{
    (void)arg;

    uint8_t wire[PACKET_WIRE_SIZE];

    while (true) {
        SensorPacket pkt;
        if (!ringbuf_read(&g_ring, &pkt)) {
            vTaskDelay(pdMS_TO_TICKS(1U));
            continue;
        }

        if (!packet_serialise(&pkt, wire, sizeof(wire))) {
            ESP_LOGE(TAG, "Serialisation failed");
            continue;
        }

        uart_write_bytes(UART_PORT, (const char *)wire, PACKET_WIRE_SIZE);
    }
}

/* ── Entry point ─────────────────────────────────────────────────────────── */

void app_main(void)
{
    ESP_LOGI(TAG, "ESP32 Sensor Logger v%u starting", PACKET_VERSION);

    /* Initialise HAL peripherals */
    ESP_ERROR_CHECK_WITHOUT_ABORT(hal_imu_init());
    ESP_ERROR_CHECK_WITHOUT_ABORT(hal_encoder_init());
    ESP_ERROR_CHECK_WITHOUT_ABORT(hal_battery_init());

    /* Initialise ring buffer */
    if (!ringbuf_init(&g_ring, _ring_storage, RING_BUF_CAPACITY)) {
        ESP_LOGE(TAG, "Ring buffer init failed — halting");
        return;
    }

    /* Configure UART0 — 921600 8N1, no flow control (SWRQ_008) */
    const uart_config_t uart_cfg = {
        .baud_rate  = (int)UART_BAUD_RATE,
        .data_bits  = UART_DATA_8_BITS,
        .parity     = UART_PARITY_DISABLE,
        .stop_bits  = UART_STOP_BITS_1,
        .flow_ctrl  = UART_HW_FLOWCTRL_DISABLE,
        .source_clk = UART_SCLK_DEFAULT,
    };
    ESP_ERROR_CHECK(uart_driver_install(UART_PORT, 256, 0, 0, NULL, 0));
    ESP_ERROR_CHECK(uart_param_config(UART_PORT, &uart_cfg));
    ESP_ERROR_CHECK(uart_set_pin(UART_PORT, UART_TX_PIN, UART_RX_PIN,
                                 UART_PIN_NO_CHANGE, UART_PIN_NO_CHANGE));

    /* Spawn tasks */
    xTaskCreate(sensor_acquisition_task, "sensor_acq",
                4096U, NULL, configMAX_PRIORITIES - 1, NULL);
    xTaskCreate(uart_tx_task, "uart_tx",
                4096U, NULL, configMAX_PRIORITIES - 2, NULL);

    ESP_LOGI(TAG, "Tasks started — logging at %u Hz", SAMPLE_RATE_HZ);
}
