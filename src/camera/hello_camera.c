#include <fcntl.h>
#include <linux/videodev2.h>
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

void proccess_image(void *image_buff, int size) {
    FILE *f = fopen("/root/photos/image", "wb");
    fwrite(image_buff, 1, size, f);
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


  while (getchar() != 'q') {
    int buff_index = take_buff(fd);
    if(buff_index == -1 ){
        perror("failed on take_buff");
        break;
    }

    proccess_image(buffers[buff_index], 10591744);

    queue_buff(fd, buff_index);
  }

  close(fd);

  return 0;
}
