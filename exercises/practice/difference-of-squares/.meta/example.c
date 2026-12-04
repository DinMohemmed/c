#include "difference_of_squares.h"

unsigned int sum_of_squares(unsigned int number)
{
   unsigned int squares_sum = 0;

   /* Sum squares of the first N natural numbers (1..number inclusive); 0 returns 0. */
   for (unsigned int natural = 1; natural <= number; natural++) {
      squares_sum += natural * natural;
   }

   return squares_sum;
}

unsigned int square_of_sum(unsigned int number)
{
   unsigned int sum = 0;

   for (unsigned int i = 0; i <= number; i++) {
      sum += i;
   }

   return (sum * sum);
}

unsigned int difference_of_squares(unsigned int number)
{
   return (square_of_sum(number) - sum_of_squares(number));
}
