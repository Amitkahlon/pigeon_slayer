/*
 * Reads one detector message from stdin and prints its fields: proves the
 * message format (see vision_protocol.py) parses in C with sscanf.
 *
 *   F <seq> <t_ms> <img_w> <img_h> <n>[ <cx> <cy> <w> <h> <conf>]...
 */
#include <stdio.h>

#define MAX_BIRDS 16

struct bird {
	int cx, cy, w, h;
	double conf;
};

int main(void)
{
	char line[1024];
	int seq, img_w, img_h, n, used, pos;
	double t_ms;
	struct bird birds[MAX_BIRDS];

	if (!fgets(line, sizeof(line), stdin))
		return 1;
	if (sscanf(line, "F %d %lf %d %d %d%n", &seq, &t_ms, &img_w, &img_h,
		   &n, &pos) != 5 || n < 0 || n > MAX_BIRDS)
		return 2;
	for (int i = 0; i < n; i++) {
		struct bird *b = &birds[i];

		if (sscanf(line + pos, " %d %d %d %d %lf%n", &b->cx, &b->cy,
			   &b->w, &b->h, &b->conf, &used) != 5)
			return 3;
		pos += used;
	}
	printf("seq=%d t_ms=%.1f img=%dx%d n=%d\n", seq, t_ms, img_w, img_h, n);
	for (int i = 0; i < n; i++)
		printf("bird %d: cx=%d cy=%d w=%d h=%d conf=%.2f\n", i,
		       birds[i].cx, birds[i].cy, birds[i].w, birds[i].h,
		       birds[i].conf);
	return 0;
}
