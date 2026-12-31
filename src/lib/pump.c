#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>

// #include <periphery/gpio.h>

// #define CHIP "/dev/gpiochip0"
// #define LINE 17

// static gpio_t *gpio_out;

// int pump_init() {
//   gpio_out = gpio_new();

//   if (gpio_open(gpio_out, "/dev/gpiochip0", 17, GPIO_DIR_OUT_LOW) < 0) {
//     fprintf(stderr, "led open\n");
//     return -1;
//   }

//   return 0;
// }

// int pump_on() {
//   if (gpio_write(gpio_out, true) < 0) {
//     fprintf(stderr, "gpio_write(): %s\n", gpio_errmsg(gpio_out));
//     exit(1);
//   };

//   return 0;
// }

// int pump_off() {

//   if (gpio_write(gpio_out, false) < 0) {
//     fprintf(stderr, "gpio_write(): %s\n", gpio_errmsg(gpio_out));
//     exit(1);
//   };

//   return 0;
// }

// int pump_close() {
//   gpio_close(gpio_out);
//   gpio_free(gpio_out);

//   return 0;
// }


 #include <periphery/led.h>

  #include "pump.h"

  #define LIGHT_ON false //in pi it works the other way around
  #define LIGHT_OFF true


  static led_t *led;

  int pump_init() {
    led = led_new();

    if (led_open(led, "ACT") < 0) {
      fprintf(stderr, "led_open(): %s\n", led_errmsg(led));
      return -1;
    }

    // start with it off. This also stops the blinking for the SD card
    return pump_off();
  }

  int pump_on() {
    if (led_write(led, LIGHT_ON) < 0) {
      fprintf(stderr, "led_write(): %s\n", led_errmsg(led));
      return -1;
    }
    return 0;
  }

  int pump_off() {
    if (led_write(led, LIGHT_OFF) < 0) {
      fprintf(stderr, "led_write(): %s\n", led_errmsg(led));
      return -1;
    }
    return 0;
  }

  int pump_close() {
    led_close(led);
    led_free(led);
    return 0;
  }  