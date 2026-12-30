/* 
    This is an hello world check camera.
    its starts a stream of photos and save it on the pi when you press enter.
 */

#include "../lib/aim.h"
#include "../lib/bird.h"
#include "../lib/camera.h"
#include "../lib/light.h"

#include <poll.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

int main(int argc, char **argv) {

  // ./pigeon_camera         look for the duck, but stay still
  // ./pigeon_camera track   also turn towards the duck
  // ./pigeon_camera photo   only take pictures, without the model
  int track = argc > 1 && strcmp(argv[1], "track") == 0;
  int photo_only = argc > 1 && strcmp(argv[1], "photo") == 0;

  if (!photo_only && bird_init("/root/models/duck2.onnx") == -1) {
    return -1;
  }

  if (track && aim_init() == -1) {
    return -1;
  }

  if (camera_open() == -1) {
    return -1;
  }

  int count = 0;
  int photo = 0; // the number of the next saved photo

  struct pollfd keyboard = {.fd = 0, .events = POLLIN};

  while (1) {
    void *picture = camera_take();
    if (picture == NULL) {
      break;
    }

    auto_exposure(picture);

    if (poll(&keyboard, 1, 0) > 0) {
      char key;
      if (read(0, &key, 1) == 1 && key == '\n') {
        camera_save(picture, 10591744);

        // camera_save always writes image.ppm, so give it its own name
        char name[64];
        snprintf(name, sizeof(name), "/root/photos/image_%d.ppm", photo);
        if (rename("/root/photos/image.ppm", name) == -1) {
          perror("Could not save the photo");
        } else {
          printf("saved %s\n", name);
          photo++;
        }
      }
    }

    int x, y;
    int moved = 0;
    if (!photo_only && find_bird(picture, &x, &y) == 1) {
      printf("duck at %d, %d\n", x, y);
      if (track) {
        moved = aim(x, y);
      }
    }

    camera_give_back();

    // The waiting pictures are from before the camera moved: skip them
    for (int i = 0; moved && i < 4; i++) {
      if (camera_take() != NULL) {
        camera_give_back();
      }
    }

    count++;
    if (!photo_only) {
      printf("picture: %d\n", count);
    }
  }

  camera_close();

  return 0;
}
