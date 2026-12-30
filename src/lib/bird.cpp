#include "bird.h"
#include "light.h"

#include <cstdio>
#include <opencv2/core.hpp>    // cv::Mat, a picture in memory
#include <opencv2/dnn.hpp>     // loads and runs the AI model
#include <opencv2/imgproc.hpp> // resize and colour conversion

static cv::dnn::Net net;

#define MODEL_SIZE 960 // the model gets a picture of 960x960

int bird_init(const char *model_path) {
  try {
    net = cv::dnn::readNetFromONNX(model_path);
  } catch (const cv::Exception &e) {
    fprintf(stderr, "Could not load the model %s\n", model_path);
    return -1;
  }
  return 0;
}

int find_bird(const void *image_buff, int *x, int *y) {
  // A square picture, so the duck isn't squashed. The bottom stays black.
  cv::Mat picture = cv::Mat::zeros(PICTURE_WIDTH, PICTURE_WIDTH, CV_8UC3);
  make_picture(image_buff, picture.data);

  net.setInput(cv::dnn::blobFromImage(picture, 1 / 255.0, cv::Size(MODEL_SIZE, MODEL_SIZE)));
  cv::Mat output = net.forward("output0"); // the positions and scores
  const float *result = output.ptr<float>();

  const int COUNT = 18900; // how many guesses the model makes
  const int BIRD = 4;      // 4 position rows, then the score of our duck

  int best = 0;
  for (int i = 1; i < COUNT; i++) {
    if (result[BIRD * COUNT + i] > result[BIRD * COUNT + best])
      best = i;
  }
  if (result[BIRD * COUNT + best] < 0.4)
    return 0;

  *x = result[0 * COUNT + best] * 1932 / MODEL_SIZE;
  *y = result[1 * COUNT + best] * 1932 / MODEL_SIZE;
  return 1;
}
