/**
 * @file hal_battery.h
 * @brief HAL interface for battery voltage ADC.
 *
 * @implements DD_BATTERY_HAL
 */
#ifndef HAL_BATTERY_H
#define HAL_BATTERY_H

#include <stdint.h>

/**
 * @brief Initialise the battery ADC channel.
 * @return 0 on success, negative errno on failure.
 */
int hal_battery_init(void);

/**
 * @brief Read battery voltage in millivolts.
 * @param[out] mv  Pointer to caller-allocated voltage variable.
 * @return 0 on success, negative errno on failure.
 */
int hal_battery_read_mv(uint16_t *mv);

#endif /* HAL_BATTERY_H */
