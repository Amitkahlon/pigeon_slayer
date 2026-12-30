#include "light.h"

#include <fcntl.h>
#include <linux/videodev2.h>
#include <math.h>
#include <stdio.h>
#include <sys/ioctl.h>
#include <unistd.h>

#define SENSOR_FILE "/dev/v4l-subdev2" // the sensor's settings
#define MIN_EXPOSURE 4
#define MAX_EXPOSURE 2242

#define BLACK 12       // what the sensor gives for black
#define FULL 250       // from here a raw value is (almost) cut off
#define RAW_TARGET 150 // how bright the bright parts of the raw picture should be
#define TARGET 235     // and how bright they should be in the finished picture
#define CURVE 1.8      // more than 1 makes the dark parts brighter
#define STRONGER 1.35  // more than 1 makes the colours stronger
#define SHARPEN 0.8    // more than 0 makes the edges sharper
#define AROUND 3       // sharpen: compare with this many pixels on each side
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

// The brightness of the bright parts of a raw picture: only 2% is brighter.
// colors: the same for each colour
static struct colors bright_parts(const void *image_buff) {
  const unsigned char *data = image_buff;
  int counts[3][256] = {0}; // how many pixels have each value: red, green, blue
  int total = 0;

  for (int y = 0; y < 2192; y += 20) {
    const unsigned char *row1 = data + y * 4832;
    const unsigned char *row2 = row1 + 4832;

    for (int x = 0; x < 3864; x += 20) {
      int i = (x / 4) * 5;
      counts[0][row2[i]]++;
      counts[1][row1[i]]++;
      counts[2][row1[i + 1]]++;
      total++;
    }
  }

  float level[3];
  for (int c = 0; c < 3; c++) {
    int value = 255;
    int brighter = counts[c][value];
    while (value > BLACK + 1 && brighter < total / 50) {
      value--;
      brighter += counts[c][value];
    }
    level[c] = value - BLACK;
  }
  return (struct colors){level[0], level[1], level[2]};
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

  // Look at the bright parts, not at the average: a small bright duck on a
  // dark table must not become white
  float brightness = bright_parts(image_buff).green;
  if (brightness > RAW_TARGET * 0.8 && brightness < RAW_TARGET * 1.2)
    return; // good enough

  int exposure = get_exposure();
  if (exposure == -1)
    return;

  // Twice too bright: half the exposure. At most 8 times more or less at once
  float change = limit(RAW_TARGET / brightness, 0.125, 8);
  if (brightness >= FULL - BLACK && change > 0.4)
    change = 0.4; // cut off: it is even brighter than we can see
  int better = limit(exposure * change + 0.5, MIN_EXPOSURE, MAX_EXPOSURE);
  if (better != exposure) {
    set_exposure(better);
    wait = WAIT;
  }
}

struct colors find_colors(const void *image_buff) {
  // Over a whole picture, red, green and blue are usually about equal, but
  // the sensor sees less red and blue. The limits keep a picture that is
  // really full of one colour (sky, grass) from going wrong.
  struct colors average = averages(image_buff, 1);
  float red = limit(average.green / limit(average.red, 1, 255), 1, 3);
  float blue = limit(average.green / limit(average.blue, 1, 255), 1, 3);

  // Then make the bright parts almost white, and nothing more than that
  struct colors bright = bright_parts(image_buff);
  float brightest = fmaxf(bright.green, fmaxf(bright.red * red, bright.blue * blue));

  // Not less than this, or what is cut off (really white) becomes pink
  float green = limit(TARGET / brightest, 255.0 / (255 - BLACK), 20);

  return (struct colors){red * green, green, blue * green};
}

// Fills a table with the finished brightness (0 to 255) of every raw value.
// steps: how many raw values there are for one step of the 8-bit value
static void fill_table(unsigned char *table, int size, int steps, float times) {
  for (int i = 0; i < size; i++) {
    float value = limit(((float)i / steps - BLACK) * times, 0, 255);
    table[i] = powf(value / 255, 1 / CURVE) * 255 + 0.5;
  }
}

static int limit_255(int value) {
  return value < 0 ? 0 : value > 255 ? 255 : value;
}

// Adds to each pixel how much it differs from the pixels around it
static void sharpen(unsigned char *rgb) {
  static unsigned char grey[PICTURE_HEIGHT][PICTURE_WIDTH];
  static unsigned short sums[PICTURE_HEIGHT][PICTURE_WIDTH];
  const int size = 2 * AROUND + 1;
  const int amount = SHARPEN * 256;

  // sums: each pixel together with its neighbours on the left and right
  for (int y = 0; y < PICTURE_HEIGHT; y++) {
    unsigned char *p = rgb + y * PICTURE_WIDTH * 3;
    for (int x = 0; x < PICTURE_WIDTH; x++, p += 3)
      grey[y][x] = (p[0] + 2 * p[1] + p[2]) / 4;

    int sum = 0;
    for (int x = 0; x < size; x++)
      sum += grey[y][x];
    for (int x = AROUND; x < PICTURE_WIDTH - AROUND; x++) {
      sums[y][x] = sum;
      if (x + AROUND + 1 < PICTURE_WIDTH)
        sum += grey[y][x + AROUND + 1] - grey[y][x - AROUND];
    }
  }

  // The same up and down, and then the difference
  for (int y = AROUND; y < PICTURE_HEIGHT - AROUND; y++) {
    int total[PICTURE_WIDTH] = {0};
    for (int k = -AROUND; k <= AROUND; k++)
      for (int x = AROUND; x < PICTURE_WIDTH - AROUND; x++)
        total[x] += sums[y + k][x];

    for (int x = AROUND; x < PICTURE_WIDTH - AROUND; x++) {
      int difference = grey[y][x] - total[x] / (size * size);
      if (difference > -3 && difference < 3)
        continue; // only noise, don't make it stronger

      int add = difference * amount / 256;
      unsigned char *p = rgb + (y * PICTURE_WIDTH + x) * 3;
      p[0] = limit_255(p[0] + add);
      p[1] = limit_255(p[1] + add);
      p[2] = limit_255(p[2] + add);
    }
  }
}

void make_picture(const void *image_buff, unsigned char *rgb) {
  const unsigned char *data = image_buff;
  struct colors times = find_colors(image_buff);

  // Red and blue have 10 bits, and green is the sum of two pixels: 11 bits
  static unsigned char reds[1024], greens[2048], blues[1024];
  fill_table(reds, 1024, 4, times.red);
  fill_table(greens, 2048, 8, times.green);
  fill_table(blues, 1024, 4, times.blue);

  const int strong = STRONGER * 256;
  unsigned char *p = rgb;

  // Every 2x2 block of the sensor becomes one pixel:  G B
  //                                                   R G
  for (int y = 0; y < 2192; y += 2) {
    const unsigned char *row1 = data + y * 4832;
    const unsigned char *row2 = row1 + 4832;

    for (int x = 0; x < 3864; x += 2) {
      // 4 pixels are packed into 5 bytes: one byte each, and the last byte
      // has the 2 lowest bits of all four
      int group = (x / 4) * 5;
      int i = group + x % 4;
      int shift = (x % 4) * 2;
      int low1 = row1[group + 4] >> shift;
      int low2 = row2[group + 4] >> shift;

      int green1 = row1[i] << 2 | (low1 & 3);
      int blue = row1[i + 1] << 2 | (low1 >> 2 & 3);
      int red = row2[i] << 2 | (low2 & 3);
      int green2 = row2[i + 1] << 2 | (low2 >> 2 & 3);

      int r = reds[red], g = greens[green1 + green2], b = blues[blue];

      // Stronger colours: push each one away from grey
      int grey = (r + g + b) / 3;
      *p++ = limit_255(grey + (r - grey) * strong / 256);
      *p++ = limit_255(grey + (g - grey) * strong / 256);
      *p++ = limit_255(grey + (b - grey) * strong / 256);
    }
  }

  sharpen(rgb);
}
