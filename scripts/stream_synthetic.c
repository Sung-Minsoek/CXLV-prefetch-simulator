#include <stdio.h>
#include <stdlib.h>

#define KB(x) (x << 10)
#define MB(x) (x << 20)
#define GB(x) (x << 30)

#define SIZE MB(512)

int main()
{
	char *array;
	array = (char *)malloc(SIZE * sizeof(char));

	for (unsigned long long i = 0; i < SIZE; i++) {
		array[i] = 1;
	}

	unsigned long sum = 0;

	for (unsigned long long i = 0; i < SIZE; i++) {
		sum += array[i];
	}

	printf("Sum: %lu\n", sum);

	free(array);

	return 0;
}
