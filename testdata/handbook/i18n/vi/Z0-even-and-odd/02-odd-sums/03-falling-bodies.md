---
title: Vật rơi
source: content/Z0-even-and-odd/02-odd-sums/03-falling-bodies.md
source_hash: 0732a28d
translator: the tests of phb
reviewed_by: ""
---

Các số lẻ cũng cho biết vật rơi như thế nào. Galileo cho một quả cầu lăn xuống một mặt dốc dài và đánh dấu vị trí của nó sau những khoảng thời gian bằng nhau [@galilei1638]. Trong khoảng thứ nhất, thứ hai, thứ ba và thứ tư, quả cầu đi được những quãng đường theo tỉ lệ $1 : 3 : 5 : 7$, như @law:odd-numbers phát biểu. Theo @thm:odd-sum, tổng quãng đường sau một, hai, ba và bốn khoảng là $1$, $4$, $9$ và $16$, các số chính phương.

::: experiment xp:inclined-plane (Mặt phẳng nghiêng của Galileo)
Một quả cầu đồng lăn xuống một rãnh trên tấm ván dài dựa vào một giá đỡ. Một đồng hồ nước đo những khoảng thời gian bằng nhau. Trong mỗi khoảng, quả cầu đi xa hơn khoảng trước, và các quãng đường tăng theo các số lẻ [@galilei1638, Third Day].
:::

::: law law:odd-numbers (Quy tắc số lẻ) {evidence=xp:inclined-plane,lab:ramp lean="none: một định luật của tự nhiên; bằng chứng là thí nghiệm và bài thực hành"}
Một vật bắt đầu từ trạng thái đứng yên và rơi tự do đi được những quãng đường theo tỉ lệ $1 : 3 : 5 : 7 : \dots$ trong những khoảng thời gian bằng nhau.
:::

::: model mod:no-air (Rơi không có không khí) {lean="none: một mô hình của thế giới, không phải một mệnh đề toán học"}
Không khí không làm vật chậm lại, và tốc độ của vật tăng thêm cùng một lượng trong mỗi khoảng thời gian.
:::

::: derivation der:odd-steps (Từ số chính phương đến số lẻ) {lean="none: bước đi từ mô hình đến định luật chỉ dùng tổng các số lẻ"}
Theo @mod:no-air, quãng đường sau $n$ khoảng là $n^2$ đơn vị. Quãng đường mà vật đi được trong khoảng thứ $n$ là
$$
n^2 - (n - 1)^2 = 2n - 1,
$$
số lẻ thứ $n$.
:::

::: estimate est:four-seconds (Rơi trong bốn giây)
Một hòn đá rơi khoảng $5$ mét trong giây đầu tiên. Trong ba giây tiếp theo, nó rơi xa gấp $3$, $5$ và $7$ lần, nên sau bốn giây nó đã rơi khoảng $5 \cdot 16 = 80$ mét.
:::

::: simulation sim:fall (Các bước của một lần rơi) {sim=fall interactive=gnomons}
Chương trình cộng tốc độ của mỗi bước vào quãng đường, rồi in quãng đường của mỗi bước và tổng. Phép thử của nó kiểm tra rằng tổng sau $n$ bước là $n^2$ với mọi $n$ đến $100$.
:::

::: misconception mis:heavy-falls-faster (Vật nặng rơi nhanh hơn)
Nhiều người nghĩ rằng một hòn đá nặng rơi nhanh hơn một hòn đá nhẹ. Khi không có không khí, cả hai đi được cùng quãng đường trong cùng thời gian. Hai quả cầu có khối lượng khác nhau trong @lab:ramp cho thấy điều đó.
:::

::: lab lab:ramp (Số lẻ trên mặt dốc) {kind=home kit=kitchen adult=true}
Dựa một tấm kệ dài lên một chồng sách và thả một viên bi lăn xuống từ trạng thái đứng yên. Vỗ tay theo một nhịp đều, và ở mỗi tiếng vỗ, một người giúp dán một mẩu băng dính ở chỗ viên bi đang ở. Đo khoảng cách giữa các mẩu băng dính: chúng tăng theo $1$, $3$, $5$ và $7$ lần khoảng cách đầu tiên. Làm lại với một quả cầu nặng hơn và so sánh các mẩu băng dính.

::: safety
Đặt tấm kệ thấp và trên sàn nhà, để nó không thể đổ lên chân. Nhặt hết bi sau buổi thực hành: chúng là những vật nhỏ mà trẻ nhỏ có thể nuốt phải.
:::
:::
