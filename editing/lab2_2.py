"""实验2.2：语音编辑（叠加、卷积、真正重采样）。"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import time
import wave
from pathlib import Path
import numpy as np
from scipy import signal
from scipy.io import wavfile
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
DEFAULT_INPUT = ROOT / '输入语音' / 'C2_2_y.wav'
SEED = 20261029
ALPHAS = (0.001, 0.01, 0.1, 0.5, 1.0)


def vector(a) -> np.ndarray:
    a = np.asarray(a, dtype=np.float64)
    if a.ndim != 1 or not np.isfinite(a).all():
        raise ValueError('输入须为有限数值组成的一维实数序列。')
    return a


def normalize(a) -> np.ndarray:
    a = vector(a)
    peak = np.max(np.abs(a)) if a.size else 0.0
    return a / peak if peak else np.zeros_like(a)


def add_signals(a, b) -> np.ndarray:
    """任意长度序列尾部补零；输出长度max(N,M)。允许空输入。"""
    a, b = vector(a), vector(b)
    result = np.zeros(max(a.size, b.size), dtype=np.float64)
    result[:a.size] += a
    result[:b.size] += b
    return result


def convolve_direct(a, b) -> np.ndarray:
    """自行按卷积定义编写；O(NM)，用于短序列对照。空输入约定返回空。"""
    a, b = vector(a), vector(b)
    if not a.size or not b.size:
        return np.empty(0)
    result = np.zeros(a.size + b.size - 1)
    for n in range(result.size):
        for k in range(max(0, n - b.size + 1), min(a.size - 1, n) + 1):
            result[n] += a[k] * b[n-k]
    return result


def convolve_fft(a, b) -> np.ndarray:
    """自行组合FFT完成线性卷积，先补零到至少N+M-1，避免循环混叠。"""
    a, b = vector(a), vector(b)
    if not a.size or not b.size:
        return np.empty(0)
    length = a.size + b.size - 1
    fft_length = 1 << (length - 1).bit_length()
    return np.fft.irfft(np.fft.rfft(a, fft_length) * np.fft.rfft(b, fft_length),
                        fft_length)[:length]


def read_audio(path: Path) -> tuple[int, np.ndarray]:
    fs, x = wavfile.read(path)
    if x.dtype.kind == 'u':
        x = x.astype(np.float64) - 2 ** (x.dtype.itemsize * 8 - 1)
    else:
        x = x.astype(np.float64)
    if x.ndim == 2:
        x = x.mean(axis=1)
    x = normalize(x)
    if not x.size or not np.any(x):
        raise ValueError('语音文件为空或完全静音。')
    return int(fs), x


def save_audio(path: Path, x: np.ndarray, fs: int, gain: float) -> dict:
    """分析数组与播放增益分开；记录增益，不悄悄对每个扫幅结果独立归一化。"""
    scaled = vector(x) * gain
    if np.max(np.abs(scaled), initial=0) > 1.000001:
        raise ValueError('导出会削波，请调整播放增益。')
    pcm = np.rint(np.clip(scaled, -1, 1) * 32767).astype('<i2')
    wavfile.write(path, fs, pcm)
    return dict(file=path.name, rate_hz=fs, samples=len(x), duration_s=len(x)/fs,
                export_gain=float(gain), raw_peak=float(np.max(np.abs(x), initial=0)),
                raw_rms=float(np.sqrt(np.mean(x*x))) if x.size else 0.0,
                sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def play_files(paths: list[Path], output_device: int | None, log: Path) -> None:
    import pyaudio
    pa = pyaudio.PyAudio()
    results = []
    try:
        for path in paths:
            stream = None
            started = time.monotonic()
            try:
                print('播放：', path.name, flush=True)
                with wave.open(str(path), 'rb') as wf:
                    stream = pa.open(format=pa.get_format_from_width(wf.getsampwidth()),
                                     channels=wf.getnchannels(), rate=wf.getframerate(),
                                     output=True, output_device_index=output_device)
                    while True:
                        data = wf.readframes(1024)
                        if not data:
                            break
                        stream.write(data)
                results.append(dict(file=path.name, status='stream completed',
                                    wall_seconds=round(time.monotonic()-started, 3)))
            except Exception as exc:
                results.append(dict(file=path.name, status='failed', error=str(exc)))
            finally:
                if stream:
                    stream.stop_stream()
                    stream.close()
                log.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
    finally:
        pa.terminate()
    if any(r['status'] != 'stream completed' for r in results):
        raise RuntimeError('部分播放失败，详见playback_check.json。')


def configure_plots():
    plt.rcParams.update({'font.sans-serif': ['Microsoft YaHei', 'SimHei', 'DejaVu Sans'],
                         'axes.unicode_minus': False, 'font.size': 10,
                         'axes.spines.top': False, 'axes.spines.right': False,
                         'savefig.dpi': 170})


def plot_rows(path: Path, rows, xlim=None, ylim=None):
    fig, axes = plt.subplots(len(rows), 1, figsize=(10, 2.15*len(rows)), layout='constrained')
    for ax, (x, fs, title) in zip(np.atleast_1d(axes), rows):
        ax.plot(np.arange(len(x))/fs, x, lw=0.45, color='#167a92')
        ax.set(title=title, xlabel='时间 / s', ylabel='归一化幅度')
        if xlim: ax.set_xlim(*xlim)
        if ylim: ax.set_ylim(*ylim)
        ax.grid(alpha=0.2)
    fig.savefig(path)
    plt.close(fig)


def run_experiment(source: Path, out: Path, seed: int) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    configure_plots()
    fs, x = read_audio(source)
    if fs % 2:
        raise ValueError('本实验要求整数Hz的半采样率，请使用偶数采样率输入。')
    n = len(x)
    rng = np.random.default_rng(seed)
    noise = normalize(rng.standard_normal(n))
    h = 0.01 * noise
    mixed = add_signals(x, h)
    convolved = signal.fftconvolve(x, h, mode='full')
    own_conv = convolve_fft(x, h)
    conv_error = float(np.max(np.abs(own_conv-convolved)))
    up = signal.resample_poly(x, 2, 1)
    down = signal.resample_poly(x, 1, 2)  # 内含抗混叠低通滤波

    plot_rows(out/'01_addition.png', [(x,fs,'原始语音（峰值归一化）'),
              (h,fs,'随机信号：峰值归一化后乘 0.01'),
              (mixed,fs,'线性叠加：x[n] + 0.01 w[n]')], (0,n/fs), (-1.05,1.05))
    plot_rows(out/'02_convolution.png', [(x,fs,'原始语音'),(h,fs,'随机卷积核：0.01 w[n]'),
              (normalize(convolved),fs,f'完整卷积（仅此行按峰值归一化）：{len(convolved)} 点')],
              (0,len(convolved)/fs),(-1.05,1.05))
    plot_rows(out/'03_resampling.png', [(normalize(x),fs,f'原始：{fs} Hz / {n} 点'),
              (normalize(up),fs*2,f'2倍采样：{fs*2} Hz / {len(up)} 点'),
              (normalize(down),fs//2,f'1/2采样：{fs//2} Hz / {len(down)} 点')],
              (0,max(n/fs,len(down)/(fs//2))),(-1.05,1.05))

    # 所有alpha使用同一个随机序列，保证对照只改变幅度。
    unit_conv = signal.fftconvolve(x, noise, mode='full')
    additions = [add_signals(x, a*noise) for a in ALPHAS]
    convolutions = [a*unit_conv for a in ALPHAS]
    mix_gain = 0.95/max(1.0, *(float(np.max(np.abs(v))) for v in additions))
    conv_gain = 0.95/max(float(np.max(np.abs(v))) for v in convolutions)
    fig, axes = plt.subplots(len(ALPHAS),2,figsize=(11,10),layout='constrained')
    sweep=[]
    max_mix=max(float(np.max(np.abs(v))) for v in additions)
    max_conv=float(np.max(np.abs(convolutions[-1])))
    for i,(a,z,c) in enumerate(zip(ALPHAS,additions,convolutions)):
        axes[i,0].plot(np.arange(n)/fs,z,lw=0.4,color='#167a92')
        axes[i,1].plot(np.arange(len(c))/fs,c/max_conv,lw=0.4,color='#be7045')
        axes[i,0].set(title=f'叠加 alpha={a:g}',ylim=(-max_mix*1.05,max_mix*1.05),xlim=(0,n/fs))
        axes[i,1].set(title=f'卷积 alpha={a:g}（统一比例）',ylim=(-1.05,1.05),xlim=(0,len(c)/fs))
        for ax in axes[i]:
            ax.set(xlabel='时间 / s',ylabel='归一化参考幅度'); ax.grid(alpha=0.2)
        snr=10*np.log10(np.sum(x*x)/np.sum((a*noise)**2))
        sweep.append(dict(alpha=a,snr_db=float(snr),addition_peak=float(np.max(np.abs(z))),
                          convolution_peak=float(np.max(np.abs(c))),
                          convolution_rms=float(np.sqrt(np.mean(c*c)))))
    fig.savefig(out/'04_noise_amplitude.png');plt.close(fig)

    # 简短序列直接法、NumPy、SciPy比较；完整语音用自行实现的FFT法比较。
    a=rng.normal(size=257);b=rng.normal(size=129)
    compare=[]; direct=None
    for name,fn in [('自行直接卷积',convolve_direct),('NumPy卷积',np.convolve),
                     ('SciPy直接卷积',lambda a,b:signal.convolve(a,b,method='direct')),
                     ('自行FFT卷积',convolve_fft)]:
        start=time.perf_counter();v=fn(a,b);elapsed=time.perf_counter()-start
        if direct is None: direct=v
        compare.append(dict(method=name,length=len(v),max_abs_error=float(np.max(np.abs(v-direct))),
                            time_ms=elapsed*1000))
    compare.append(dict(method='完整语音：自行FFT对SciPy FFT',length=len(own_conv),
                        max_abs_error=conv_error,time_ms=None))
    arrays=dict(speech=x,noise_unit=noise,noise_scaled=h,addition=mixed,
                convolution=convolved,resampled_2x=up,resampled_half=down)
    np.savez_compressed(out/'analysis_arrays.npz',**arrays)
    files=[]
    def export(name,values,rate,gain):
        files.append(save_audio(out/name,values,rate,gain))
    export('C2_2_original.wav',x,fs,0.95)
    export('C2_2_noise_001.wav',h,fs,0.95)
    export('C2_2_add_001.wav',mixed,fs,0.95/max(1,float(np.max(np.abs(mixed)))))
    export('C2_2_convolution_001.wav',convolved,fs,0.95/float(np.max(np.abs(convolved))))
    resample_gain=0.95/max(1,float(np.max(np.abs(up))),float(np.max(np.abs(down))))
    export('C2_2_resample_2x.wav',up,fs*2,resample_gain)
    export('C2_2_resample_half.wav',down,fs//2,resample_gain)
    for a,z,c in zip(ALPHAS,additions,convolutions):
        tag=f'{a:g}'.replace('.','p')
        export(f'sweep_add_{tag}.wav',z,fs,mix_gain)
        export(f'sweep_conv_{tag}.wav',c,fs,conv_gain)
    result=dict(source=str(source.resolve()),source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                provenance='Default bundled input: synthetic Chinese speech from experiment 2.1; not a microphone recording. If custom input is supplied, its provenance is the user input.',
                fs=fs,samples=n,seed=seed,noise_distribution='standard normal, then peak normalized',
                main_alpha=0.01,convolution_length=len(convolved),sweep=sweep,comparison=compare,
                unequal_add_example=add_signals([1,2,3],[10,20]).tolist(),
                gains=dict(sweep_add=mix_gain,sweep_convolution=conv_gain,resampling=resample_gain),files=files)
    (out/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    for name,records in [('files.csv',files),('noise_sweep.csv',sweep),('convolution_comparison.csv',compare)]:
        with (out/name).open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(records[0]));w.writeheader();w.writerows(records)
    print(f'完成：{n}点，fs={fs}Hz，卷积{len(convolved)}点，FFT最大误差{conv_error:.3g}',flush=True)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,default=DEFAULT_INPUT)
    parser.add_argument('--out',type=Path,default=ROOT/'实验结果')
    parser.add_argument('--seed',type=int,default=SEED)
    parser.add_argument('--play',action='store_true',help='处理后播放原语音、叠加、卷积及两档重采样')
    parser.add_argument('--play-sweep',action='store_true',help='再播放五组扫幅音频，约103秒')
    parser.add_argument('--play-only',action='store_true',help='仅播放已生成的主要结果')
    parser.add_argument('--output-device',type=int)
    args=parser.parse_args()
    if not args.play_only: run_experiment(args.input.resolve(),args.out.resolve(),args.seed)
    if args.play or args.play_only:
        paths=[args.out/name for name in ['C2_2_original.wav','C2_2_add_001.wav',
               'C2_2_convolution_001.wav','C2_2_resample_2x.wav','C2_2_resample_half.wav']]
        if args.play_sweep:
            for a in ALPHAS:
                tag=f'{a:g}'.replace('.','p')
                paths.extend([args.out/f'sweep_add_{tag}.wav',args.out/f'sweep_conv_{tag}.wav'])
        play_files(paths,args.output_device,args.out/'playback_check.json')


if __name__=='__main__':
    try: main()
    except KeyboardInterrupt: raise SystemExit('用户中止。')
    except Exception as exc: raise SystemExit(f'实验未完成：{exc}')
