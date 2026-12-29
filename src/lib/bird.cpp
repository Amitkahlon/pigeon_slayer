#include "bird.h"

#include <cstdio>
#include <opencv2/core.hpp>    // cv::Mat, a picture in memory
#include <opencv2/dnn.hpp>     // loads and runs the AI model
#include <opencv2/imgproc.hpp> // resize and colour conversion

extern "C" int brighten(int value, int times);
static cv::dnn::Net net;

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
  const unsigned char *data = (const unsigned char *)image_buff;
  cv::Mat picture = cv::Mat::zeros(1932, 1932, CV_8UC3);

  for (int row = 0; row < 1096; row++) {
    const unsigned char *row1 = data + row * 2 * 4832;
    const unsigned char *row2 = row1 + 4832;
    for (int col = 0; col < 1932; col++) {
      int i = (col * 2 / 4) * 5 + (col * 2) % 4;
      picture.at<cv::Vec3b>(row, col) =
          cv::Vec3b(brighten(row1[i + 1], 18), // blue
                    brighten(row1[i], 8),      // green
                    brighten(row2[i], 14));    // red
    }
  }

  net.setInput(cv::dnn::blobFromImage(picture, 1 / 255.0, cv::Size(640, 640),
                                      cv::Scalar(), true));
  cv::Mat output = net.forward();
  const float *result = output.ptr<float>();

  const int COUNT = 8400;  // how many guesses the model makes
  const int BIRD = 4 + 14; // 4 position rows, then 80 kinds; bird is 14

  int best = 0;
  for (int i = 1; i < COUNT; i++) {
    if (result[BIRD * COUNT + i] > result[BIRD * COUNT + best])
      best = i;
  }
  if (result[BIRD * COUNT + best] < 0.4)
    return 0;

  *x = result[0 * COUNT + best] * 1932 / 640;
  *y = result[1 * COUNT + best] * 1932 / 640;
  return 1;
}
