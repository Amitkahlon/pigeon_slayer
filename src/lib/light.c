#include "light.h"

#include <fcntl.h>
#include <linux/videodev2.h>
#include <stdio.h>
#include <sys/ioctl.h>
#include <unistd.h>

#define SENSOR_FILE "/dev/v4l-subdev2" // the sensor's settings
#define MIN_EXPOSURE 4
#define MAX_EXPOSURE 2242

#define BLACK 12       // what the sensor gives for black
#define FULL 250       // from here a raw value is (almost) cut off
#define RAW_TARGET 40  // the raw brightness we want from the camera
#define TARGET 110     // the brightness we want in the finished picture
#define WAIT 6         // pictures until a new exposure is visible

// The averages of a raw picture, from one 2x2 block out of every 400:  G B
//                                                                      R G
// skip_full: leave out blocks that are cut off, their colour is wrong
static struct colors averages(const void *image_buff, int skip_full) {
  const unsigned char *data = image_buff;
  long red = 0, green = 0, blue = 0;
  int count = 0;

  for (int y = 0; y < 2192; y += 40) {
    const unsigned char *row1 = data + y * 4832;
    const unsigned char *row2 = row1 + 4832;

    for (int x = 0; x < 3864; x += 40) {
      int i = (x / 4) * 5; // 4 pixels are packed into 5 bytes

      if (skip_full && (row1[i] >= FULL || row1[i + 1] >= FULL || row2[i] >= FULL))
        continue;

      green += row1[i];
      blue += row1[i + 1];
      red += row2[i];
      count++;
    }
  }

  struct colors result = {0, 0, 0};
  if (count > 0) {
    result.red = (float)red / count - BLACK;
    result.green = (float)green / count - BLACK;
    result.blue = (float)blue / count - BLACK;
  }
  return result;
}

static float limit(float value, float min, float max) {
  if (value < min)
    return min;
  if (value > max)
    return max;
  return value;
}

int average_brightness(const void *image_buff) {
  // green is the colour the sensor sees best
  return limit(averages(image_buff, 0).green, 0, 255);
}

int get_exposure(void) {
  int fd = open(SENSOR_FILE, O_RDWR);
  if (fd == -1) {
    perror("Could not open the sensor");
    return -1;
  }

  struct v4l2_control control = {.id = V4L2_CID_EXPOSURE};
  int result = ioctl(fd, VIDIOC_G_CTRL, &control);
  if (result == -1)
    perror("Could not read the exposure");

  close(fd);
  return result == -1 ? -1 : control.value;
}

int set_exposure(int value) {
  int fd = open(SENSOR_FILE, O_RDWR);
  if (fd == -1) {
    perror("Could not open the sensor");
    return -1;
  }

  struct v4l2_control control = {.id = V4L2_CID_EXPOSURE};
  control.value = limit(value, MIN_EXPOSURE, MAX_EXPOSURE);
  int result = ioctl(fd, VIDIOC_S_CTRL, &control);
  if (result == -1)
    perror("Could not set the exposure");

  close(fd);
  return result;
}

void auto_exposure(const void *image_buff) {
  // Pictures already waiting in the trays still have the old exposure
  static int wait = WAIT;
  if (wait > 0) {
    wait--;
    return;
  }

  int brightness = average_brightness(image_buff);
  if (brightness > RAW_TARGET * 0.8 && brightness < RAW_TARGET * 1.2)
    return; // good enough

  int exposure = get_exposure();
  if (exposure == -1)
    return;

  // Twice too bright: half the exposure. At most 8 times more or less at once
  float change = limit((float)RAW_TARGET / (brightness + 1), 0.125, 8);
  int better = limit(exposure * change + 0.5, MIN_EXPOSURE, MAX_EXPOSURE);
  if (better != exposure) {
    set_exposure(better);
    wait = WAIT;
  }
}

struct colors find_colors(const void *image_buff) {
  // Over a whole picture, red, green and blue are usually about equal.
  // So multiply each one until its average reaches the target.
  struct colors average = averages(image_buff, 1);
  struct colors times;

  times.green = limit(TARGET / limit(average.green, 1, 255), 1, 20);

  // The sensor sees less red and blue. The limits keep a picture that is
  // really full of one colour (sky, grass) from going wrong.
  times.red = times.green * limit(average.green / limit(average.red, 1, 255), 1, 3);
  times.blue = times.green * limit(average.green / limit(average.blue, 1, 255), 1, 3);
  return times;
}

int fix_color(int value, float times) {
  return limit((value - BLACK) * times, 0, 255);
}
