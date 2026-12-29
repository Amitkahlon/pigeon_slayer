/* Takes pictures with the camera, through V4L2 (/dev/video0). */
#ifndef CAMERA_H
#define CAMERA_H

/* Opens the camera and starts the stream. Returns 0 when OK, -1 on error. */
int camera_open(void);

/* Waits for the next picture and returns it, or NULL on error.
 * Call camera_give_back() when you are done with it. */
void *camera_take(void);
int camera_give_back(void);

/* Saves a picture to /root/photos/image.ppm */
void camera_save(void *image_buff, int size);

void camera_close(void);

#endif
