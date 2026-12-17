// Command fall steps a fall without air: the speed grows by the same amount in each step of time, and the distance
// grows by the speed. It prints the distance of each step and the total.
package main

import "fmt"

// Steps returns the distance of each of the first n steps and the total after each step, in units of the first step.
func Steps(n int) (step, total []int) {
	speed, dist := 0, 0
	for k := 1; k <= n; k++ {
		d := 2*speed + 1 // the mean speed of step k, in units of the first step
		speed++
		dist += d
		step = append(step, d)
		total = append(total, dist)
	}
	return step, total
}

func main() {
	step, total := Steps(6)
	for k := range step {
		fmt.Printf("step %d: %d, total %d\n", k+1, step[k], total[k])
	}
}
