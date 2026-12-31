/* Sweeps the pan servo slowly from one side to the other and back, until you
 * press Ctrl+C.
 *
 *   ./pigeon_search        11 degrees per second
 *   ./pigeon_search 22     another speed, from 1 to 22 degrees per second
 *
 * The servo has no speed setting: it always jumps to a new position as fast as
 * it can. So a slow motion is many tiny jumps, at an even pace.
 */
#include "../app/servo.h"

#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <unistd.h>

// Sweep between these angles. They must be inside the safe angles in servo.c
#define FROM 10
#define TO 170

// The servo chip divides each 20 ms pulse period into 4096 parts, so the servo
// can only stand on fixed positions, about 0.44 degrees apart. We count in
// those positions, because then every jump has exactly the same size
#define PERIOD_NS 20000000.0
#define NS_PER_POSITION (PERIOD_NS / 4096)

// The same pulse as in servo.c: 0.5 ms is 0 degrees, 2.5 ms is 180 degrees
#define NS_AT_ZERO 500000.0
#define NS_PER_DEGREE (2000000.0 / 180)
#define DEGREES_PER_POSITION (NS_PER_POSITION / NS_PER_DEGREE)

#define SOFT_POSITIONS 25 // start and stop gently over this many positions

static double to_position(double degrees) {
  return (NS_AT_ZERO + degrees * NS_PER_DEGREE) / NS_PER_POSITION;
}

static double to_degrees(int position) {
  return (position * NS_PER_POSITION - NS_AT_ZERO) / NS_PER_DEGREE;
}

// The file with the length of the pulse. It stays open, so writing is quick
static int open_duty(void) {
  char path[192];
  snprintf(path, sizeof(path), "%s/duty_cycle", pan.dir);
  int fd = open(path, O_RDWR);
  if (fd == -1)
    perror(path);
  return fd;
}

static int write_position(int fd, int position) {
  char text[32];
  int length = snprintf(text, sizeof(text), "%ld", (long)(position * NS_PER_POSITION));
  if (pwrite(fd, text, length, 0) != length) {
    perror("Could not move the servo");
    return -1;
  }
  return 0;
}

// Moves one position at a time from one position to another
static int sweep(int fd, int from, int to, double seconds_per_position) {
  int direction = to > from ? 1 : -1;
  int total = abs(to - from);

  struct timespec next;
  clock_gettime(CLOCK_MONOTONIC, &next);

  for (int i = 1; i <= total; i++) {
    if (write_position(fd, from + direction * i) == -1)
      return -1;

    // Wait up to 3 times longer near both ends, for a gentle start and stop
    int to_end = i < total - i ? i : total - i;
    double wait = seconds_per_position;
    if (to_end < SOFT_POSITIONS)
      wait *= 3 - 2.0 * to_end / SOFT_POSITIONS;

    // Sleep until an exact time, not for a duration: then small delays don't
    // add up, and the pace stays even
    next.tv_nsec += wait * 1e9;
    while (next.tv_nsec >= 1000000000) {
      next.tv_nsec -= 1000000000;
      next.tv_sec++;
    }
    clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &next, NULL);
  }
  return 0;
}

int main(int argc, char **argv) {
  double speed = argc > 1 ? atof(argv[1]) : 8; // degrees per second
  if (!(speed >= 1 && speed <= 22)) {
    fprintf(stderr, "The speed must be from 1 to 22 degrees per second\n");
    return 1;
  }

  if (servo_init(&pan) == -1)
    return 1;

  int fd = open_duty();
  if (fd == -1)
    return 1;

  if (FROM < pan.min || TO > pan.max) {
    fprintf(stderr, "%d to %d is outside the safe angles\n", FROM, TO);
    return 1;
  }
  int first = (int)to_position(FROM) + 1;
  int last = (int)to_position(TO);

  // Start from where the servo was last sent, so it doesn't jump at the start
  char text[32] = "";
  int position = 0;
  if (pread(fd, text, sizeof(text) - 1, 0) > 0)
    position = atol(text) / NS_PER_POSITION + 0.5;
  if (to_degrees(position) < pan.min || to_degrees(position) > pan.max)
    position = (first + last) / 2; // unknown: go to the middle

  if (servo_set_angle(&pan, to_degrees(position)) == -1)
    return 1;

  printf("sweeping from %.1f to %.1f degrees, %.1f degrees per second\n",
         to_degrees(first), to_degrees(last), speed);

  int target = first;
  while (1) {
    if (sweep(fd, position, target, DEGREES_PER_POSITION / speed) == -1)
      return 1;
    position = target;
    target = target == first ? last : first; // now to the other side
  }
}
