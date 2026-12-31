#include "aim.h"
#include "../app/servo.h"

// The middle of the picture: this is where we want the target
#define MIDDLE_X 966
#define MIDDLE_Y 548

#define DEGREES_PER_PIXEL 0.05 // how much to turn for every pixel
#define CLOSE_ENOUGH 40        // pixels: don't move for less than this

static double pan_angle = 90;
static double tilt_angle = 90;

// Turns one servo, but never outside its safe angles
static void turn(struct servo *s, double *angle, double degrees) {
  *angle += degrees;
  if (*angle < s->min)
    *angle = s->min;
  if (*angle > s->max)
    *angle = s->max;
  servo_set_angle(s, *angle);
}

int aim_init(void) {
  if (servo_init(&pan) == -1 || servo_init(&tilt) == -1)
    return -1;
  if (servo_set_angle(&pan, pan_angle) == -1)
    return -1;
  return servo_set_angle(&tilt, tilt_angle);
}

int aim(int x, int y) {
  int right = x - MIDDLE_X; // how far the target is to the right
  int down = y - MIDDLE_Y;  // and how far down
  int moved = 0;

  if (right > CLOSE_ENOUGH || right < -CLOSE_ENOUGH) {
    turn(&pan, &pan_angle, -right * DEGREES_PER_PIXEL); // smaller is right
    moved = 1;
  }
  if (down > CLOSE_ENOUGH || down < -CLOSE_ENOUGH) {
    turn(&tilt, &tilt_angle, down * DEGREES_PER_PIXEL); // bigger is down
    moved = 1;
  }
  return moved;
}

void aim_pan_step(double degrees) { turn(&pan, &pan_angle, degrees); }

void aim_tilt_middle(void) {
  if (tilt_angle != 90)
    turn(&tilt, &tilt_angle, 90 - tilt_angle);
}

double aim_pan_angle() {
  return pan_angle;
}


double aim_tilt_angle() {
  return tilt_angle;
}