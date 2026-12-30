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

/* Finds the multipliers that give a picture natural colours. */
struct colors find_colors(const void *image_buff);

/* The size of a finished picture */
#define PICTURE_WIDTH 1932
#define PICTURE_HEIGHT 1096

/* Turns a raw picture into a finished one: natural and stronger colours, good
 * brightness, sharper edges. rgb gets 3 bytes for every pixel (red, green,
 * blue), so it needs room for PICTURE_WIDTH * PICTURE_HEIGHT * 3 bytes. */
void make_picture(const void *image_buff, unsigned char *rgb);

#ifdef __cplusplus
}
#endif

#endif
