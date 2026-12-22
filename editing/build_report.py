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
DATA = ROOT / '实验结果'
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

r=json.loads((DATA/'results.json').read_text(encoding='utf-8'))
v=json.loads((DATA/'validation.json').read_text(encoding='utf-8'))
fs,n=r['fs'],r['samples']
duration=n/fs
files={f['file']:f for f in r['files']}

p('语音信号处理基础实验', 'small')
p('实验 2.2<br/>语音编辑', 'title')
p('Python 实现 · 合成语音演示 · 2026年10月29日', 'small')
h('一、实验目的与完成内容')
p('掌握不同长度语音序列的线性叠加；理解离散卷积与完整卷积长度；掌握带滤波的内插、抽取及采样率转换。本实验完成教程2.2.3的三项要求，以及2.2.4的全部三道思考题。')
p('实验包括：读取并归一化语音；生成等长随机信号，峰值归一化后乘0.01并叠加；计算语音与随机序列的完整卷积并与叠加比较；执行2倍和1/2倍真正重采样；改变随机信号幅度进行对照；自行实现叠加、直接卷积及FFT卷积并校验。')
h('二、输入与参数')
p('<b>输入沿用实验2.1的中文合成语音，不是本人录音。</b>内容为“语音信号处理实验，采样让声音变成数字”，由Windows中文语音Microsoft Huihui Desktop合成，前后补静音。已独立复制为输入语音/C2_2_y.wav，实验可单独运行。')
table([['参数','本次设定'],['采样率 / 编码',f'{fs} Hz / 16 bit PCM / 单声道'],['帧数 / 持续时间',f'{n}点 / {duration:.6f} s（含首尾静音）'],['随机信号','固定种子20261029，标准正态分布，峰值归一化'],['随机幅度alpha','主实验0.01；思考题0.001、0.01、0.1、0.5、1'],['卷积 / 重采样','完整线性卷积 / resample_poly低通滤波重采样']], [120,CW-120])
h('三、原理与实现约定')
p('记原始语音峰值归一化后为x[n]，随机序列峰值归一化后为w[n]，h[n]=alpha·w[n]。线性叠加为z[n]=x[n]+h[n]；不同长度序列在尾部补零，结果长度为max(N,M)。')
p('完整卷积为c[n]=Σ x[k]h[n-k]，输出长度N+M-1。将h看作滤波器的脉冲响应，卷积会叠加大量延迟的语音副本，改变频谱并延长序列。它与逐点相加的含义不同。')
p('重采样同时改变采样率和样本数，保持T=N/fs基本不变。上采样中的低通滤波抑制频谱镜像；下采样前的低通滤波防止混叠。本节采用真正重采样，语速和音调原则上保持。')
p('教材图2-3的第三行标注为卷积且时长加倍，与“叠加”文字要求不一致。本实验以文字要求为准，分别绘制加法和完整卷积。', 'small')

page('实验要求1：语音与随机信号叠加')
h('四、步骤与波形')
p('使用wavfile.read读取语音，转浮点后除以自身绝对峰值；使用default_rng生成等长高斯随机序列，按峰值归一化后乘0.01。采用plt.plot与子图显示原语音、随机信号和叠加结果。')
figure('01_addition.png',CW,CW*0.645,'图1  三个子图共用纵轴尺度。噪声峰值为0.01，因此视觉上较小，未将其再次归一化放大。横轴单位为秒。')
code('''fs, x = read_audio(input_path)
w = normalize(np.random.default_rng(20261029).standard_normal(len(x)))
h = 0.01 * w
z = add_signals(x, h)
t = np.arange(len(x)) / fs''')
h('结果与分析')
p(f'三个序列的长度均为{n}，持续时间均为{duration:.6f} s。随机信号的绝对峰值为0.01；叠加结果的绝对峰值为{r["sweep"][1]["addition_peak"]:.6f}。原语音的主要包络保留，静音区加入微弱随机起伏。')
p('以全段原语音为参考，按10·log10(Σx²/Σh²)计算信噪比。此指标包含首尾静音，依赖所选语音与归一化方法，不能把alpha=0.01直接当成固定40 dB信噪比。')
p(f'<b>本次主实验全段SNR为{r["sweep"][1]["snr_db"]:.2f} dB。</b>预期试听仍可辨认原句并伴随较弱噪声；这属于信号关系与SNR支持的听感预期，不作为人工听辨记录。')

page('实验要求2：卷积与叠加的区别')
h('五、完整线性卷积')
figure('02_convolution.png',CW,CW*0.645,'图2  原语音、0.01倍随机序列、完整卷积。仅第三行按自身峰值归一化以便观察形状；前两行共用原语音幅度参考。')
table([['操作','输出点数','持续时间 / s','主要作用'],['线性叠加',n,f'{duration:.6f}','添加独立干扰'],['完整卷积',r['convolution_length'],f'{r["convolution_length"]/fs:.6f}','随机长脉冲响应滤波']], [95,90,120,CW-305])
p(f'两个输入均为{n}点，因此完整卷积长度为{n}+{n}-1={r["convolution_length"]}点。相应时长为2T-1/fs，接近原语音时长的两倍；文件尾部还可能存在静音或极小浮点残差，不能把文件时长等同于有效发声时长。')
p('叠加只把随机干扰逐点加入原语音，原语音时间位置保留。卷积对应频域乘法C(f)=X(f)H(f)，会改变频谱幅度与相位，并因长随机核而显著扩散时间结构。预期听感更弥散，清晰度可能下降；本次没有进行人工识别率测量。')
h('计算与试听的幅度处理')
p('主计算使用scipy.signal.fftconvolve(..., mode="full")，避免长序列直接卷积的二次时间开销；另用自行组合FFT的函数计算同一结果。分析数组保留未经播放归一化的浮点值。')
p(f'主卷积的原始绝对峰值为{r["sweep"][1]["convolution_peak"]:.6f}。为便于试听，主卷积WAV独立调整到峰值0.95；因此它适合对比波形特征与清晰度，不能与原声的播放音量直接比较原始能量。扫幅结果另采用共同增益。')

page('实验要求3：升采样与降采样')
h('六、真正改变采样率')
figure('03_resampling.png',CW,CW*0.645,'图3  各序列按各自的采样率建立秒单位时间轴，并分别按峰值归一化展示。三幅图使用一致的时间范围。')
table([['序列','采样率','样本数','时长 / s'],['原始',f'{fs} Hz',n,f'{duration:.6f}'],['2倍采样',f'{2*fs} Hz',2*n,f'{duration:.6f}'],['1/2倍采样',f'{fs//2} Hz',(n+1)//2,f'{((n+1)//2)/(fs//2):.6f}']], [105,105,130,CW-340])
code('''up = signal.resample_poly(x, 2, 1)
down = signal.resample_poly(x, 1, 2)
wavfile.write(up_path, 2 * fs, up_pcm)
wavfile.write(down_path, fs // 2, down_pcm)''')
p('样本数与采样率同比变化，三段语音时长一致，语速与音调原则上不变。32 kHz结果的样点更密，不会恢复原采集缺失的频率细节；8 kHz结果只能保留低于4 kHz的频带，高频细节减少。滤波也可能使局部峰值略有变化。')
p(f'独立验证：1 kHz测试正弦在16、32、8 kHz三个采样率下的频谱峰均为1 kHz。原6 kHz正弦在转8 kHz时被抑制约{-v["six_khz_rejection_db"]:.2f} dB（去除边缘瞬态后计算RMS），验证抗混叠滤波有效。')
p('与实验2.1相比：仅修改WAV头采样率会改变播放时长和音调；本节调用重采样函数同时改变序列长度，达到保持实际时长的采样率转换。', 'small')

page('思考题2：改变随机信号幅度')
p('固定同一随机序列，只改变alpha。左列为叠加，右列为卷积；每一列均使用统一幅度参考，以免逐行峰值归一化掩盖幅度规律。')
figure('04_noise_amplitude.png',CW,CW*10/11,'图4  五档幅度对照。卷积列统一除以alpha=1时的卷积峰值；低alpha的波形较小属于真实比例变化。')
p('各幅图均以秒为时间单位。统一纵轴尺度直观显示随机幅度增加的影响；原始高分辨率图另附，可单独放大查看。')
page('思考题2结果与思考题1')
h('幅度变化的定量结果')
table([['alpha','叠加SNR / dB','叠加峰值','卷积RMS'],*[[f'{s["alpha"]:g}',f'{s["snr_db"]:.2f}',f'{s["addition_peak"]:.4f}',f'{s["convolution_rms"]:.6f}'] for s in r['sweep']]], [85,135,130,CW-350])
p('叠加：alpha每增大10倍，干扰功率增大100倍，SNR下降20 dB。波形逐渐被随机起伏覆盖，预期噪声更明显；若直接转16位而不调整增益，较大幅度还可能造成削波。本次导出统一留出峰值余量。')
p('卷积：x*(alpha·w)=alpha·(x*w)。正alpha变化只会同比改变幅度，归一化后的波形完全相同，不能据此声称噪声越大、卷积语音质量就越差。固定播放增益时主要体现为响度变化；极低幅度下16位量化也会有影响。')

h('思考题1：任意长度信号叠加')
code('''def add_signals(a, b):
    a, b = vector(a), vector(b)
    result = np.zeros(max(len(a), len(b)))
    result[:len(a)] += a
    result[:len(b)] += b
    return result''')
p('例如[1,2,3]与[10,20]叠加为[11,22,3]，长度为3。短序列只在尾部补零；浮点运算避免整数叠加溢出。空序列按长度0处理。')
page('思考题3与验证结论')
h('思考题3：自行卷积与库函数比较')
code('''def convolve_direct(a, b):
    a, b = vector(a), vector(b)
    if not len(a) or not len(b): return np.empty(0)
    result = np.zeros(len(a) + len(b) - 1)
    for n in range(len(result)):
        lo = max(0, n - len(b) + 1)
        hi = min(len(a) - 1, n)
        for k in range(lo, hi + 1):
            result[n] += a[k] * b[n-k]
    return result''')
p('直接法按定义求和，时间复杂度O(NM)。已与NumPy和SciPy直接法对同一257点、129点随机序列进行比较；另自行实现FFT补零、频域乘法与逆变换，用于完整长语音，避免循环卷积混叠。')
table([['比较方法','输出长度','最大绝对误差'],*[[s['method'],s['length'],f'{s["max_abs_error"]:.3g}'] for s in r['comparison']]], [270,90,CW-360])
p('误差属于浮点舍入量级。已知例[1,2,3]*[1,-1]=[1,1,1,-3]也正确。耗时记录在convolution_comparison.csv；该值为单次本机测量，不据此概括算法性能。', 'small')
h('七、校验、播放与结论')
play_path=DATA/'playback_check.json'
plays=json.loads(play_path.read_text(encoding='utf-8')) if play_path.exists() else []
count=sum(s['status']=='stream completed' for s in plays)
p(f'共通过{v["total_passed"]}项数值与文件检查，覆盖非等长叠加、卷积边界、库函数一致性、重采样频率、WAV编码及防削波。已正常结束的播放数据流为{count}段；该记录证明程序完成数据发送，不代表完成人工听辨。')
p('结果表明：叠加改变干扰强度；卷积引入长脉冲响应滤波与时间扩展；真正重采样保持时长与音调并改变可用带宽。全部代码、图表、16个WAV及未量化分析数组已附，可双击“一键运行实验.cmd”复现。')
p('依据：用户提供《语音信号处理Python版实验教程（2-6章）》PDF第10至15页；重点为2.2.3实验要求及2.2.4思考题。合成输入来源与播放增益详见使用说明。', 'small')

def footer(c,doc):
    c.setStrokeColor(TEAL);c.setLineWidth(1);c.line(44,H-35,W-44,H-35)
    c.setFont('CN',8);c.setFillColor(colors.HexColor('#65747e'))
    c.drawString(44,25,'实验2.2 | 语音编辑 | 合成语音演示')
    c.drawRightString(W-44,25,str(doc.page))
path=OUT/'实验2.2_语音编辑_实验报告.pdf'
doc=SimpleDocTemplate(str(path),pagesize=A4,leftMargin=44,rightMargin=44,topMargin=49,bottomMargin=44,
                      title='实验2.2 语音编辑',author='')
doc.build(story,onFirstPage=footer,onLaterPages=footer)
print(path)
