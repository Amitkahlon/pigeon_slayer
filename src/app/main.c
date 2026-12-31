/* Pigeon Slayer control app. For now: move one servo by hand.
 *
 *   ./pigeon_app pan 90       turn the pan servo to 90 degrees
 *   ./pigeon_app tilt off     let the tilt servo go limp
 */
#include "servo.h"
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#include "../lib/aim.h"
#include "../lib/bird.h"
#include "../lib/camera.h"
#include "../lib/light.h"

#define PICTURE_SIZE 10591744

static unsigned char mailbox[PICTURE_SIZE]; // the newest picture
static int new_picture = 0;                 // 1 = the AI hasn't taken it yet

static unsigned char ai_picture[PICTURE_SIZE];

static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t doorbell = PTHREAD_COND_INITIALIZER;

void *camera_thread(void *arg) {

  int count = 0;

  while (1) {
    void *picture = camera_take();
    if (picture == NULL) {
      break;
    }

    auto_exposure(picture);

    pthread_mutex_lock(&lock);
    memcpy(mailbox, picture, PICTURE_SIZE);
    new_picture = 1;
    pthread_cond_signal(&doorbell);
    pthread_mutex_unlock(&lock);

    camera_give_back();

    count++;
    if ((count % 30) == 0) {
      printf("camera: %d pictures\n", count);
    }
  }

  return NULL;
}

void *ai_thread(void *arg) {
  while (1) {
    pthread_mutex_lock(&lock);
    while (new_picture != 1) {
      pthread_cond_wait(&doorbell, &lock);
    }

    memcpy(ai_picture, mailbox, PICTURE_SIZE);
    new_picture = 0;
    pthread_mutex_unlock(&lock);

    // ai finding the duck.
    int x, y;

    if (find_bird(ai_picture, &x, &y) == 1) {
      printf("duck at %d, %d\n", x, y);
      if (aim(x, y) == 1) {
        usleep(300000); // give the servos time to get there
        pthread_mutex_lock(&lock);
        new_picture = 0; // throw away the picture from before
        pthread_mutex_unlock(&lock);
      }
    }
  }

  return NULL;
}

int main(int argc, char **argv) {
  if (bird_init("/root/models/duck4.onnx") == -1) {
    return -1;
  }

  if (aim_init() == -1) {
    return -1;
  }

  if (camera_open() == -1) {
    perror("Camera failed on open n\n");
    return -1;
  }

  pthread_t camera, ai;

  pthread_create(&camera, NULL, camera_thread, NULL);
  pthread_create(&ai, NULL, ai_thread, NULL);

  printf("main: both started\n");

  pthread_join(camera, NULL);
  pthread_join(ai, NULL);

  printf("main: done\n");
  return 0;
}
