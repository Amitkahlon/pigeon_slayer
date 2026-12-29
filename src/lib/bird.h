/* Finds birds in a camera picture, using an AI model with OpenCV. */
#ifndef BIRD_H
#define BIRD_H

/* The code is C++, but the functions can be called from C. */
#ifdef __cplusplus
extern "C" {
#endif

/* Loads the model file. Call it once, at the start.
 * Returns 0 when OK, -1 on error. */
int bird_init(const char *model_path);

/* Looks for a bird in one picture (a full camera tray).
 * Returns 1 if it found one, and puts its centre in x and y (pixels).
 * Returns 0 if there is no bird, -1 on error. */
int find_bird(const void *image_buff, int *x, int *y);

#ifdef __cplusplus
}
#endif

#endif
