# 彩窗灯箱的表单与颜色

## 登记投影片

`ingest` 接受 `{band, length, offset, hex}`，按带号写绝对位置。`seal` 表单只有 `band`。封存需要完整覆盖，并计算 SHA-256。同址同字节可重送，其他交叠会被拒绝。`read-band` 解释旧式 `CF0\n` 单片，每格由 `P`、十进制孔号、滤片色和分号组成。`!` 表示终带。空格可在记录之间。`original` 以 `{band, start, end}` 读取半开原始区间。

新读头以 `CF1\n` 开头，把孔号、前片色和后片色分三道交错出带：`P<孔号>;`、`A<色码>;`、`B<色码>;`。孔号 0 到 63，十进制且无前导零；色码沿用 `W/C/M/Y`。`|` 闭合一段，要求三道等长、非空且各不超过 32 项，按道内出现次序把第 n 个 P/A/B 配成一个孔；栅后开始下一段。`!` 在已闭合的非空带后终带。孔号全带唯一，且须从 0 连续到最后一孔。ASCII 空白只出现在记录之间。截断、漏项、无效符号、重复孔号和终带后垃圾都报原带字节位置。`read-band` 对 CF1 返回每孔的 `front`、`rear` 和来自 P/A/B 的三段半开原字节区间，整带与任意字节切片结果一致。

## 制片与挂框

`book` 用 `id,title,edition,samples` 登记滤片册。`W/C/M/Y` 分别代表透明、青、品红、黄，其亮通道为 RGB、GB、RB、RG。两道滤片共用的亮通道决定组合色。

`file-frame` 用 `id,band,pane,extent,stock,cells` 保存人工制片卡。`file-band-frame` 用 `id,band,pane,stock` 直接按封存原件生成制片卡，孔位从 0 连续到最后一孔。`stock` 取 `fused` 或 `loose`。孔位从零开始，恰覆盖 `extent` 个孔，每项有 `slot,front,rear,witness`，其中 `witness` 为封带上的一到三个字节区间。`make` 用 `id,card` 生产冻结的成品 `light` 或可拆的 `front,rear` PPM。`export` 将指定成品叶片输出为二进制 P6 文件。

`box` 用 `id,kit,width,lamp,pedestal` 登记台座。`permanent` 只收成品，`teaching` 只收双活动片。`mount` 用 `id,product,box,operator` 安装。宽度与类型吻合后，每台与每套片同一时刻各有一个装框。`remove` 用 `mount,operator` 移走展片。

## 测光与凭证

`observe` 用 `id,mount,lamp,light,sheets` 提交实际拍到的逐孔颜色。`sheets` 是物理片名到逐孔颜色的对象。有效颜色包含白、青、品红、黄，以及 `R/G/B/K` 红、绿、蓝、黑。`release` 用 `id,mount,reading` 为通过的实测签收。`verify` 重查原量测与成品证明，`inspection` 可查该场其它实读。`eligible-receipts` 以 `{receipts,use}` 查询适用于 `gallery` 主展台或 `workshop` 教学场的凭证。

`flip` 用 `id,mount,operator,face` 登记实物翻面，`face` 取 `front` 或 `back`；同一操作号重送保持原样，不会翻回。`mounting` 与 `flip-log` 报告当前观察面与翻框记录。`observe` 按安装当前观察面核对期望：背面期望为各孔序反转后的颜色，实测随读数记录面别。`release` 只签与当前观察面一致的实测，凭证注明面别；翻面后原正面凭证仍可通过 `verify` 复核。
