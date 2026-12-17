package main

import "testing"

// The distance of step k is the k-th odd number, and the total after n steps is n squared.
func TestSteps(t *testing.T) {
	step, total := Steps(100)
	for k := 1; k <= 100; k++ {
		if step[k-1] != 2*k-1 {
			t.Errorf("step %d: got %d, want %d", k, step[k-1], 2*k-1)
		}
		if total[k-1] != k*k {
			t.Errorf("total after %d steps: got %d, want %d", k, total[k-1], k*k)
		}
	}
}
