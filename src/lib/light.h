/* Keeps the camera pictures at a good brightness, and fixes their colours. */
#ifndef LIGHT_H
#define LIGHT_H

#ifdef __cplusplus
extern "C" {
#endif

/* How much to multiply each colour, see find_colors() */
struct colors {
  float red, green, blue;
};

/* The average brightness of a raw picture: 0 is black, 243 is all white. */
int average_brightness(const void *image_buff);

/* How long the camera collects light, 4 to 2242.
 * Both return -1 on error; set_exposure() returns 0 when OK. */
int get_exposure(void);
int set_exposure(int value);

/* Makes the exposure a bit better. Call it once for every picture. */
void auto_exposure(const void *image_buff);

/* Finds the multipliers that give a picture natural colours, and
 * fix_color() uses one of them on one raw value. Returns 0 to 255. */
struct colors find_colors(const void *image_buff);
int fix_color(int value, float times);

#ifdef __cplusplus
}
#endif

#endif
