---
title: Falling bodies
---

The odd numbers also tell how things fall. Galileo let a ball roll down a long slope and marked where it was after equal steps of time [@galilei1638]. In the first, second, third and fourth step the ball covered distances in the ratio $1 : 3 : 5 : 7$, as @law:odd-numbers says. By @thm:odd-sum, the total distances after one, two, three and four steps are $1$, $4$, $9$ and $16$, the square numbers.

::: experiment xp:inclined-plane (Galileo's inclined plane)
A bronze ball rolls down a groove in a long board that leans on a support. A water clock measures equal steps of time. In each step the ball covers more than in the step before, and the distances grow as the odd numbers [@galilei1638, Third Day].
:::

::: law law:odd-numbers (The rule of odd numbers) {evidence=xp:inclined-plane,lab:ramp lean="none: a law of nature; the evidence is the experiment and the lab"}
A body that starts from rest and falls freely covers distances in the ratio $1 : 3 : 5 : 7 : \dots$ in equal steps of time.
:::

::: model mod:no-air (A fall without air) {lean="none: a model of the world, not a statement of mathematics"}
The air does not slow the body, and its speed grows by the same amount in each step of time.
:::

::: derivation der:odd-steps (From squares to odd numbers) {lean="none: the step from the model to the law uses only the sum of the odd numbers"}
By @mod:no-air the distance after $n$ steps is $n^2$ units. The distance that the body covers in step $n$ is
$$
n^2 - (n - 1)^2 = 2n - 1,
$$
the $n$-th odd number.
:::

::: estimate est:four-seconds (A fall of four seconds)
A stone falls about $5$ metres in its first second. In the next three seconds it falls $3$, $5$ and $7$ times as far, so after four seconds it has fallen about $5 \cdot 16 = 80$ metres.
:::

::: simulation sim:fall (Steps of a fall) {sim=fall interactive=gnomons}
The program adds the speed of each step to the distance and prints the distance of each step and the total. Its test checks that the total after $n$ steps is $n^2$ for each $n$ up to $100$.
:::

::: misconception mis:heavy-falls-faster (Heavy things fall faster)
Many people think that a heavy stone falls faster than a light one. Without air, both cover the same distances in the same times. Two balls of different weight in @lab:ramp show it.
:::

::: lab lab:ramp (Odd numbers on a ramp) {kind=home kit=kitchen adult=true}
Lean a long shelf on a pile of books and let a marble roll down from rest. Clap a steady beat, and at each clap a helper puts a strip of tape where the marble is. Measure the distances between the strips: they grow as $1$, $3$, $5$ and $7$ times the first one. Do it again with a heavier ball, and compare the strips.

::: safety
Keep the shelf low and on the floor, so that it cannot fall on a foot. Pick up the marbles after the lab: they are small parts that a small child can swallow.
:::
:::
