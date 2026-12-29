/* 
    This is an hello world check camera.
    its starts a stream of photos and save it on the pi when you press enter.
 */

#include <fcntl.h>
#include <linux/videodev2.h>
#include <poll.h>
#include <stdio.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <unistd.h>

#define DEV_FILE "/dev/video0"
#define BUF_COUNT 4

int print_driver_card() {
  int fd = open(DEV_FILE, O_RDWR);
  if (fd == -1) {
    printf("Could not open the dev file");
    return -1;
  }

  struct v4l2_capability cap;
  if (ioctl(fd, VIDIOC_QUERYCAP, &cap) == -1) {
    printf("Failed on ioctl");
    return -1;
  }

  printf("%s, %s \n", cap.driver, cap.card);

  close(fd);

  return 0;
}

int print_res() {
  int fd = open(DEV_FILE, O_RDWR);
  if (fd == -1) {
    printf("Could not open the dev file");
    return -1;
  }

  struct v4l2_format cap;
  cap.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
  if (ioctl(fd, VIDIOC_G_FMT, &cap) == -1) {
    printf("Failed on ioctl");
    return -1;
  }

  printf("%u, %u \n", cap.fmt.pix.width, cap.fmt.pix.height);
  close(fd);

  return 0;
}

int req_buff(int fd, int count) {
  struct v4l2_requestbuffers req = {0};
  req.count = count;
  req.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
  req.memory = V4L2_MEMORY_MMAP;
  if (ioctl(fd, VIDIOC_REQBUFS, &req) == -1) {
    printf("Failed on ioctl");
    return -1;
  }

  printf("%u, \n", req.count);
  return req.count;
}

void *map_buffer(int fd, int index) {
  struct v4l2_buffer buf = {0};
  buf.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
  buf.memory = V4L2_MEMORY_MMAP;
  buf.index = index;

  if (ioctl(fd, VIDIOC_QUERYBUF, &buf) == -1) {
    perror("Failed on ioctl");
    return MAP_FAILED;
  }

  void *start = mmap(NULL, buf.length, PROT_READ | PROT_WRITE, MAP_SHARED, fd,
                     buf.m.offset);

  return start;
}

// Remove the sensor's black level (12), make the colour brighter, stop at 255
int brighten(int value, int times) {
  value = (value - 12) * times;
  if (value < 0)
    return 0;
  if (value > 255)
    return 255;
  return value;
}

void proccess_image(void *image_buff, int size) {
  unsigned char *data = image_buff;

  FILE *f = fopen("/root/photos/image.ppm", "wb");
  if (f == NULL) {
    perror("Could not open the photo file");
    return;
  }
  fprintf(f, "P6\n1932 1096\n255\n");

  // Every 2x2 block of the sensor becomes one pixel:  G B
  //                                                   R G
  for (int y = 0; y < 2192; y += 2) {
    unsigned char *row1 = data + y * 4832;
    unsigned char *row2 = row1 + 4832;

    for (int x = 0; x < 3864; x += 2) {
      int i = (x / 4) * 5 + x % 4; // 4 pixels are packed into 5 bytes

      int green = row1[i];
      int blue = row1[i + 1];
      int red = row2[i];

      fputc(brighten(red, 14), f);
      fputc(brighten(green, 8), f);
      fputc(brighten(blue, 18), f);
    }
  }

  fclose(f);
}

int queue_buff(int fd, int index) {
  struct v4l2_buffer buf = {0};
  buf.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
  buf.memory = V4L2_MEMORY_MMAP;
  buf.index = index;

  if (ioctl(fd, VIDIOC_QBUF, &buf) == -1) {
    perror("Failed on ioctl");
    return -1;
  }

  return 0;
}

/*takes the next finished pictrue and returns its buffer index*/
int take_buff(int fd) {
  struct v4l2_buffer buf = {0};
  buf.type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
  buf.memory = V4L2_MEMORY_MMAP;

  if (ioctl(fd, VIDIOC_DQBUF, &buf) == -1) {
    perror("Failed on ioctl");
    return -1;
  }

  return buf.index;
}

int start_stream(int fd) {
  enum v4l2_buf_type type = V4L2_BUF_TYPE_VIDEO_CAPTURE;

  if (ioctl(fd, VIDIOC_STREAMON, &type) == -1) {
    perror("Failed on ioctl");
    return -1;
  }

  return 0;
}

int main(int argc, char **argv) {
  int fd = open(DEV_FILE, O_RDWR);
  if (fd == -1) {
    printf("Could not open the dev file");
    return -1;
  }

  // request buffers
  int buff_count = req_buff(fd, 4);
  if (buff_count == -1) {
    close(fd);
    perror("req buff failed");
    return -1;
  }

  // get buffers from the kernel
  void *buffers[4];
  for (int i = 0; i < buff_count; i++) {
    buffers[i] = map_buffer(fd, i);
    if (buffers[i] == MAP_FAILED) {
      close(fd);
      return -1;
    }
  }

  // qeueue all buffers
  for (int i = 0; i < buff_count; i++) {
    if (queue_buff(fd, i) == -1) {
      close(fd);
      return -1;
    }
  }

  if (start_stream(fd) == -1) {
    close(fd);
    return -1;
  }

  int count = 0;

  struct pollfd keyboard = {.fd = 0, .events = POLLIN};

  while (1) {
    int buff_index = take_buff(fd);
    if (buff_index == -1) {
      perror("failed on take_buff");
      break;
    }

    if (poll(&keyboard, 1, 0) > 0) {
      char key;
      if (read(0, &key, 1) == 1 && key == '\n') {
        proccess_image(buffers[buff_index], 10591744);
        printf("saved picture %d\n", count);
      }
    }
    // proccess_image(buffers[buff_index], 10591744);

    queue_buff(fd, buff_index);

    count++;
    printf("picture: %d, tray %d \n", count, buff_index);
  }

  close(fd);

  return 0;
}
