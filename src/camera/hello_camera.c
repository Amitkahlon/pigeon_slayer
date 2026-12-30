/* 
    This is an hello world check camera.
    its starts a stream of photos and save it on the pi when you press enter.
 */

#include "../lib/bird.h"
#include "../lib/camera.h"

#include <poll.h>
#include <stdio.h>
#include <unistd.h>

int main(int argc, char **argv) {

  if (bird_init("/root/models/yolo26s.onnx") == -1) {
    return -1;
  }

  if (camera_open() == -1) {
    return -1;
  }

  int count = 0;

  struct pollfd keyboard = {.fd = 0, .events = POLLIN};

  while (1) {
    void *picture = camera_take();
    if (picture == NULL) {
      break;
    }

    if (poll(&keyboard, 1, 0) > 0) {
      char key;
      if (read(0, &key, 1) == 1 && key == '\n') {
        camera_save(picture, 10591744);
        printf("saved picture %d\n", count);
      }
    }

    int x, y;
    if (find_bird(picture, &x, &y) == 1) {
      printf("bird at %d, %d\n", x, y);
    }

    camera_give_back();

    count++;
    printf("picture: %d\n", count);
  }

  camera_close();

  return 0;
}
