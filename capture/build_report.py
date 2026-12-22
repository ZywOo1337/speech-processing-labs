"""从已生成的实验数据构建PDF报告。需reportlab。"""
from pathlib import Path
import json
import re
from xml.sax.saxutils import escape
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak

ROOT = Path(__file__).resolve().parent
DATA = ROOT / '演示结果'
OUT = ROOT / 'output' / 'pdf'
OUT.mkdir(parents=True, exist_ok=True)
pdfmetrics.registerFont(TTFont('CN', 'C:/Windows/Fonts/simsun.ttc', subfontIndex=0))
pdfmetrics.registerFont(TTFont('CNBold', 'C:/Windows/Fonts/simhei.ttf'))
pdfmetrics.registerFont(TTFont('Code', 'C:/Windows/Fonts/consola.ttf'))
W, H = A4
CW = W - 88
TEAL = colors.HexColor('#167a92')
NAVY = colors.HexColor('#173348')
ST = {
 'title': ParagraphStyle('title', fontName='CNBold', fontSize=25, leading=34, textColor=NAVY, spaceAfter=14),
 'h1': ParagraphStyle('h1', fontName='CNBold', fontSize=17, leading=24, textColor=NAVY, spaceAfter=13),
 'h2': ParagraphStyle('h2', fontName='CNBold', fontSize=12.2, leading=19, textColor=TEAL, spaceBefore=10, spaceAfter=6),
 'body': ParagraphStyle('body', fontName='CN', fontSize=10.5, leading=17, spaceAfter=7),
 'small': ParagraphStyle('small', fontName='CN', fontSize=9, leading=14, textColor=colors.HexColor('#4d5d67'), spaceAfter=6),
 'cell': ParagraphStyle('cell', fontName='CN', fontSize=9, leading=13),
 'code': ParagraphStyle('code', fontName='Code', fontSize=8.5, leading=12, spaceAfter=1),
 'formula': ParagraphStyle('formula', fontName='Code', fontSize=12, leading=20, alignment=TA_CENTER, spaceBefore=7, spaceAfter=9),
}
story = []
def p(text, style='body'):
    story.append(Paragraph(text, ST[style]))
def h(text): p(text,'h2')
def page(title):
    if story: story.append(PageBreak())
    p(title, 'h1')
def table(rows, widths):
    data = [[Paragraph(escape(str(c)), ST['cell']) for c in r] for r in rows]
    t = Table(data, colWidths=widths, hAlign='LEFT')
    t.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e7f1f4')),
        ('VALIGN',(0,0),(-1,-1),'TOP'),
        ('LEFTPADDING',(0,0),(-1,-1),8),('RIGHTPADDING',(0,0),(-1,-1),8),
        ('TOPPADDING',(0,0),(-1,-1),7),('BOTTOMPADDING',(0,0),(-1,-1),7),
        ('LINEBELOW',(0,0),(-1,0),0.8,TEAL),
        ('LINEBELOW',(0,1),(-1,-1),0.3,colors.HexColor('#dce3e6'))]))
    story.append(t); story.append(Spacer(1,9))
def code(lines):
    for line in lines.strip('\n').splitlines():
        text = escape(line).replace(' ', '&#160;')
        text = re.sub(r'([\u3400-\u9fff]+)', r'<font name="CN">\1</font>', text)
        p(text, 'code')
    story.append(Spacer(1,7))
def figure(name, width, height, caption):
    story.append(Image(str(DATA/name), width=width, height=height))
    p(caption, 'small')

result=json.loads((DATA/'results.json').read_text(encoding='utf-8'))
rows=result['files']
play_path=DATA/'playback_check.json'
play_data=json.loads(play_path.read_text(encoding='utf-8')) if play_path.exists() else []
play_ok=len(play_data)==3 and all(r['status']=='stream completed' for r in play_data)

p('语音信号处理基础实验', 'small')
p('实验 2.1<br/>语音采集与读写', 'title')
p('Python 实现 · 合成语音演示报告 · 2026年10月29日', 'small')
h('一、实验目的与任务')
p('掌握Python访问音频设备、录制和保存WAV、读取采样数据、绘制带标注的时域波形，以及用数据流播放语音的方法；理解播放采样率对持续时间、语速和音调的影响。')
p('依据教程2.1.3完成三项任务：以16000 Hz、16 bit保存“你好，欢迎”为C2_1_y_1.wav；使用wavfile.read与plt.plot显示归一化波形；改变播放采样率并比较效果。另完成2.1.4的两道思考题及三幅subplot波形。')
h('二、数据来源与完成范围')
p('<b>本次使用中文合成语音演示，不是本人录音。</b>经用户选择，使用Windows System.Speech中的Microsoft Huihui Desktop（zh-CN），语速参数为-1。主语音为“你好，欢迎”；自选短句为“语音信号处理实验，采样让声音变成数字”。')
p('语音前后各补0.5秒静音，主语音补足5秒；自选语音较长，完整保留。真人录音程序已经提供，需使用者朗读后生成实际录音；本报告数值和图片仅对应此次合成演示。')
h('三、实验参数')
table([['参数','设定与说明'],['采样率 / 量化精度','16000 Hz / 16 bit 有符号整数PCM'],['声道 / 缓冲区','单声道 / CHUNK = 1024帧'],['主语音长度','80000帧，即5.000 s'],['变速设置','16000、32000、8000 Hz，保持PCM采样点不变'],['软件','Python、NumPy、SciPy、Matplotlib、PyAudio；Windows中文语音']], [115,CW-115])
h('四、基本原理')
p('采样使时间离散，量化使幅度离散。16 kHz采样的奈奎斯特频率为8 kHz；为避免混叠，采样前的有效信号带宽应小于8 kHz。16位PCM共有65536个量化码，整数范围为-32768至32767。')
p('单声道每帧含一个采样值。N帧对应的持续时间为T=N/fs；绘图的第n个采样时刻为t[n]=n/fs，n从0到N-1，因此最后一点为T-1/fs。')

page('实现方法与关键代码')
h('五、处理流程')
p('① 获取两段16 kHz、16 bit单声道语音；② 用wave写入WAV；③ 用scipy.io.wavfile.read回读；④ 转浮点、按峰值归一化并建立秒单位时间轴；⑤ 绘制主语音波形；⑥ 保持PCM序列不变，按三种采样率保存并绘制自选语音；⑦ 分块读取并按三种速率播放；⑧ 输出参数表与校验结果。')
h('1. 真人采集：精确控制帧数')
code('''stream = pa.open(format=pyaudio.paInt16, channels=1,
                 rate=16000, input=True, frames_per_buffer=1024)
remaining = round(16000 * seconds)
while remaining:
    count = min(1024, remaining)
    frames.append(stream.read(count, exception_on_overflow=True))
    remaining -= count''')
p('5秒录音需80000帧，不能把块数取整后总是读取1024帧，否则会少录尾段。本实现最后一块读取剩余帧，设备和文件使用结束后释放。', 'small')
h('2. 按要求读取、归一化和绘图')
code('''fs, x = wavfile.read("C2_1_y_1.wav")
x = x.astype(np.float64)
peak = np.max(np.abs(x))
y = x / peak if peak > 0 else np.zeros_like(x)
t = np.arange(len(x)) / fs
plt.plot(t, y)
plt.xlabel("时间 / s")
plt.ylabel("归一化幅度")''')
p('先转浮点，避免16位整数最小值取绝对值溢出；静音时直接输出零，避免除零。图中采用峰值归一化，文件仍保留原PCM，避免把显示处理误当成录音处理。', 'small')
h('3. 使用数据流变速播放')
code('''stream = pa.open(format=pa.get_format_from_width(2),
                 channels=1, rate=round(fs * multiplier),
                 output=True)
while True:
    data = wf.readframes(1024)
    if not data:
        break
    stream.write(data)''')
p('multiplier依次取1、2、0.5。循环以空字节b\'\'作为文件结束条件；读取帧数与声道数分别处理。完整程序含异常提示、设备选择、文件关闭与音频设备释放。', 'small')
h('参考例程的必要修正')
p('教程参考例程给出44100 Hz及双声道，与本节要求的16000 Hz并不一致。本实现按实验要求设定；不依赖缺失的speechlib，补齐归一化和坐标标注，也不使用双声道数组的size来计算时间轴。')

page('主语音结果与变速验证')
h('六、“你好，欢迎”的时域波形')
figure('waveform_main.png', CW, CW*0.33, '图1  主语音：16000 Hz、16 bit、单声道；横轴为秒，纵轴为峰值归一化幅度。')
p('波形在语音活动区出现起伏，静音区接近零。归一化后绝对峰值为1；该图展示声音的时域幅度变化，不能仅凭包络直接确定每个汉字或准确基频。')
h('七、主语音三种采样率的实测参数')
table([['采样率','帧数 N','时长 T','文件大小','速度'],
       *[[f"{r['rate_hz']} Hz",r['samples'],f"{r['duration_s']:.3f} s",f"{r['bytes']} B",s] for r,s in zip(rows[:3],['1倍','2倍','0.5倍'])]], [88,88,88,133,CW-397])
p('三个主语音文件的数据区SHA-256完全相同，说明采样顺序和数值没有改变。文件头采样率不同，80000个采样点的播放时间分别为5、2.5、10秒。PCM数据量为80000×2=160000字节；标准WAV头44字节，文件总长160044字节。')
h('幅度与编码检查')
p(f"主语音满量程归一化峰值为{rows[0]['peak']:.6f}，RMS为{rows[0]['rms']:.6f}，达到编码正负端点的采样数为{rows[0]['clipped_samples']}。表内三份文件均为16位单声道。满量程归一化指标以32768为分母，与图中按自身峰值归一化的数值含义不同。")
h('播放执行与感知说明')
if play_ok:
    p('已使用PyAudio输出数据流依次执行1、2、0.5倍速度播放，三次数据流均正常结束。程序成功发送音频数据不等同于完成主观听辨；以下描述依据时间与频率缩放原理给出的听感预期。')
else:
    p('已提供三档PyAudio数据流播放功能及可直接试听的WAV。本报告未把主观听辨作为实测记录；以下为依据时间与频率缩放原理给出的听感预期。')
p('16000 Hz：正常语速和音调。<br/>32000 Hz：语速加快到2倍，持续时间减半，音调升高约一个八度。<br/>8000 Hz：语速降至一半，持续时间加倍，音调降低约一个八度。')

page('自选语音：三种采样率对比')
p('自选短句：“语音信号处理实验，采样让声音变成数字”。以同一采样序列分别按16000、32000、8000 Hz写入三个WAV，再调用plt.plot与plt.subplot绘制于同一幅图。')
figure('waveforms_three_rates.png', CW, CW*0.8, '图2  三种采样率的归一化时域波形。统一横轴范围，便于直接比较时间压缩与拉伸。')
table([['采样率','帧数','时长 / s','相对原时长'],
       *[[f"{r['rate_hz']} Hz",r['samples'],f"{r['duration_s']:.6f}",s] for r,s in zip(rows[3:],['1','1/2','2'])]], [105,105,145,CW-355])
p('三幅图的样本数均为110066，峰值归一化后的样本幅度相同。32 kHz图在时间上压缩为一半，8 kHz图拉伸为两倍。两个声学片段之间的停顿也同比缩放。三份WAV的数据区摘要一致，验证改变的是时间解释，而非采样值。')
p('文件均为220176字节，均未出现编码端点样本。此处的8000 Hz文件不是对16000 Hz语音作抗混叠滤波后的抽取结果，不能据此评价真正8 kHz采集的语音质量。', 'small')

page('思考题答案与实验结论')
h('思考题1：解释改变播放采样率的现象')
p('设原始采样率为fs，某频率成分为f0。离散序列的每样本相位增量为2πf0/fs。以fs\'=k·fs播放时，每秒输出的样本数变为原来的k倍，因而同一段相位变化在更短或更长的时间内完成。由此得到：')
p("T' = N / (k fs) = T / k", 'formula')
p("f' = (f0 / fs) * (k fs) = k f0", 'formula')
p('当k=2，语速加倍，频率整体翻倍，音调约升高一个八度；当k=0.5，语速减半，频率整体减半，音调约降低一个八度。原来1 kHz的成分分别变为2 kHz与500 Hz。振幅样本没有改变，所以这个现象的直接原因是时间尺度改变。')
h('思考题2：三种采样率存储与subplot绘图')
p('本实验结合上一项变速要求，将题目理解为：同一段语音的PCM序列保持不变，以fs、2fs、fs/2分别写入WAV文件头，然后各自用t=n/fs建立时间轴。程序已经生成三份自选语音文件与图2，满足同图三子图、秒单位横轴、归一化纵轴的要求。')
code('''for i, rate in enumerate((16000, 32000, 8000), 1):
    path = out / f"C2_1_y_2_{rate}.wav"
    write_pcm(path, samples, rate)
    plt.subplot(3, 1, i)
    plt.plot(np.arange(len(samples)) / rate, normalize(samples))
    plt.xlabel("时间 / s")
    plt.ylabel("归一化幅度")''')
p('完整实现见lab2_1.py；图2统一三个子图的横纵坐标范围，以便对比。', 'small')
h('与真正重采样的区别')
p('如果目标是以新采样率表示同一段实际时长、保持原语速和音调，就必须同时改变样本数。以resample_poly(x, 2, 1)转32 kHz时，N变为2N；以resample_poly(x, 1, 2)转8 kHz时，N约为N/2，并在抽取前进行抗混叠低通滤波。此时N\'/fs\'约等于原时长。')
p('本节的变速保存不执行该重采样。仅提高WAV头中的采样率不会增加真实采集细节，也不能修复原始带宽限制。若教师另行指定“保持时长的采样率转换”，应采用上述重采样方案。')
h('八、结论与复现')
p('本次合成演示完成WAV创建和回读、归一化绘图、三档采样率文件、subplot对照图、数据表和两道思考题。结果验证：保持样本数时，持续时间与播放采样率成反比，频率成分与其成正比。完整代码覆盖真人录音流程，但本次没有用合成数据冒充本人录音。')
p('双击“一键真人录音.cmd”可录制两段实际语音，并生成独立的真人录音结果；也可执行python lab2_1.py --record --play。实际报告若要求本人录音，应使用该目录的实际图表替换本报告演示图表。')
p('依据：用户提供《语音信号处理Python版实验教程（2-6章）》PDF第1至9页，重点为第6页2.1.3实验要求、第7页2.1.4思考题。软件运行不依赖该PDF或教程未附的speechlib。', 'small')

def footer(c, doc):
    c.setStrokeColor(TEAL); c.setLineWidth(1)
    c.line(44,H-35,W-44,H-35)
    c.setFont('CN',8); c.setFillColor(colors.HexColor('#65747e'))
    c.drawString(44,25,'实验2.1 | 语音采集与读写 | 合成语音演示')
    c.drawRightString(W-44,25,f'{doc.page}')

path=OUT/'实验2.1_语音采集与读写_实验报告.pdf'
doc=SimpleDocTemplate(str(path), pagesize=A4, rightMargin=44,leftMargin=44,
                      topMargin=49,bottomMargin=44,title='实验2.1 语音采集与读写',author='')
doc.build(story, onFirstPage=footer, onLaterPages=footer)
print(path)
