# 彩窗灯箱的表单与颜色

## 登记投影片

`ingest` 接受 `{band, length, offset, hex}`，按带号写绝对位置。`seal` 表单只有 `band`。封存需要完整覆盖，并计算 SHA-256。同址同字节可重送，其他交叠会被拒绝。`read-band` 解释旧式 `CF0\n` 单片，每格由 `P`、十进制孔号、滤片色和分号组成。`!` 表示终带。空格可在记录之间。`original` 以 `{band, start, end}` 读取半开原始区间。

## 制片与挂框

`book` 用 `id,title,edition,samples` 登记滤片册。`W/C/M/Y` 分别代表透明、青、品红、黄，其亮通道为 RGB、GB、RB、RG。两道滤片共用的亮通道决定组合色。

`file-frame` 用 `id,band,pane,extent,stock,cells` 保存人工制片卡。`stock` 取 `fused` 或 `loose`。孔位从零开始，恰覆盖 `extent` 个孔，每项有 `slot,front,rear,witness`，其中 `witness` 为封带上的一到三个字节区间。`make` 用 `id,card` 生产冻结的成品 `light` 或可拆的 `front,rear` PPM。`export` 将指定成品叶片输出为二进制 P6 文件。

`box` 用 `id,kit,width,lamp,pedestal` 登记台座。`permanent` 只收成品，`teaching` 只收双活动片。`mount` 用 `id,product,box,operator` 安装。宽度与类型吻合后，每台与每套片同一时刻各有一个装框。`remove` 用 `mount,operator` 移走展片。

## 测光与凭证

`observe` 用 `id,mount,lamp,light,sheets` 提交实际拍到的逐孔颜色。`sheets` 是物理片名到逐孔颜色的对象。有效颜色包含白、青、品红、黄，以及 `R/G/B/K` 红、绿、蓝、黑。`release` 用 `id,mount,reading` 为通过的实测签收。`verify` 重查原量测与成品证明，`inspection` 可查该场其它实读。`eligible-receipts` 以 `{receipts,use}` 查询适用于 `gallery` 主展台或 `workshop` 教学场的凭证。
