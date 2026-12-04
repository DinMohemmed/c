#include "triangle.h"

#include <stdbool.h>

static void sort_sides(triangle_t sides, double out[3])
{
   out[0] = sides.a;
   out[1] = sides.b;
   out[2] = sides.c;

   if (out[0] > out[1]) {
      double tmp = out[0];
      out[0] = out[1];
      out[1] = tmp;
   }
   if (out[1] > out[2]) {
      double tmp = out[1];
      out[1] = out[2];
      out[2] = tmp;
   }
   if (out[0] > out[1]) {
      double tmp = out[0];
      out[0] = out[1];
      out[1] = tmp;
   }
}

static bool is_valid_sorted(const double s[3])
{
   return s[0] > 0.0 && (s[0] + s[1]) > s[2];
}

bool is_equilateral(triangle_t sides)
{
   double s[3];
   sort_sides(sides, s);
   return is_valid_sorted(s) && s[0] == s[2];
}

bool is_isosceles(triangle_t sides)
{
   double s[3];
   sort_sides(sides, s);
   return is_valid_sorted(s) && (s[0] == s[1] || s[1] == s[2]);
}

bool is_scalene(triangle_t sides)
{
   double s[3];
   sort_sides(sides, s);
   return is_valid_sorted(s) && s[0] != s[1] && s[1] != s[2];
}
