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
#include <time.h>
#include <unistd.h>

#include "../lib/aim.h"
#include "../lib/bird.h"
#include "../lib/camera.h"
#include "../lib/light.h"
#include "../lib/pump.h"

#define PICTURE_SIZE 10591744
#define ON_TARGET_ROUNDS 75

struct answer {
  int found;
  int x, y;
  double time;
};

static struct answer newest_answer;

static unsigned char mailbox[PICTURE_SIZE]; // the newest picture
static double mailbox_time;                 // when it was taken
static int new_picture = 0;                 // 1 = the AI hasn't taken it yet

static unsigned char ai_picture[PICTURE_SIZE];

static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t doorbell = PTHREAD_COND_INITIALIZER;

static pthread_mutex_t answer_lock = PTHREAD_MUTEX_INITIALIZER;

static int on_target_count = 0;

static double now(void) {
  struct timespec t;
  clock_gettime(CLOCK_MONOTONIC, &t);
  return t.tv_sec + t.tv_nsec / 1e9;
}

void *camera_thread(void *arg) {

  int count = 0;

  while (1) {
    void *picture = camera_take();
    if (picture == NULL) {
      break;
    }
    double taken = now();

    auto_exposure(picture);

    pthread_mutex_lock(&lock);
    memcpy(mailbox, picture, PICTURE_SIZE);
    mailbox_time = taken;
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
    double picture_time = mailbox_time;
    new_picture = 0;
    pthread_mutex_unlock(&lock);

    // ai finding the duck.
    int x = 0, y = 0;

    int was_found = find_bird(ai_picture, &x, &y);
    pthread_mutex_lock(&answer_lock);
    struct answer ans = {was_found, x, y, picture_time};
    newest_answer = ans;
    pthread_mutex_unlock(&answer_lock);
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

  if (pump_init() == -1) {
    return -1;
  }

  if (camera_open() == -1) {
    perror("Camera failed on open n\n");
    return -1;
  }

  pthread_t camera, ai;

  pthread_create(&camera, NULL, camera_thread, NULL);
  pthread_create(&ai, NULL, ai_thread, NULL);

  printf("Main started\n");

  double moved_at = 0; // when we last turned
  double pump_until = 0;

  while (1) {
    pthread_mutex_lock(&answer_lock);
    struct answer ans = newest_answer;
    pthread_mutex_unlock(&answer_lock);

    if (ans.found != 1) {
      on_target_count = 0;
    }

    // only use pictures taken after the last turn was finished
    if (ans.found == 1 && ans.time > moved_at + 0.3) {
      if (on_target_count == ON_TARGET_ROUNDS) {
        pump_on();
        pump_until = now() + 3;
        printf("~ spraying target ~");
      }

      if (aim(ans.x, ans.y) == 1) {
        on_target_count = 0;
        pump_until = 0;
        pump_off();

        printf("moving towards the target\n");
        moved_at = now();
      } else {
        // in case on target already
        on_target_count += 1;
      }
    }

    if (pump_until > 0 && now() > pump_until) {
      pump_off();
      pump_until = 0;
    }

    usleep(20000); // 20 ms
  }

  pthread_join(camera, NULL);
  pthread_join(ai, NULL);

  printf("main: done\n");
  return 0;
}
