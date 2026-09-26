/**
 * @file hal_encoder.h
 * @brief HAL interface for the rotary encoder.
 *
 * @implements DD_ENCODER_HAL
 */
#ifndef HAL_ENCODER_H
#define HAL_ENCODER_H

#include <stdint.h>

/**
 * @brief Initialise the encoder hardware.
 * @return 0 on success, negative errno on failure.
 */
int hal_encoder_init(void);

/**
 * @brief Read the current encoder count (signed, wraps at INT32 limits).
 * @param[out] count  Pointer to caller-allocated count variable.
 * @return 0 on success, negative errno on failure.
 */
int hal_encoder_read(int32_t *count);

#endif /* HAL_ENCODER_H */
