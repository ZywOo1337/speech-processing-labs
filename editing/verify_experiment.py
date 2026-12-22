"""实验的数值校验，覆盖思考题算法及实际WAV。"""
from pathlib import Path
import json
import wave
import numpy as np
from scipy import signal
import lab2_2 as lab

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'实验结果'
result=json.loads((OUT/'results.json').read_text(encoding='utf-8'))
a=np.load(OUT/'analysis_arrays.npz')
x,w,h,z,c,up,down=(a[k] for k in ['speech','noise_unit','noise_scaled','addition','convolution','resampled_2x','resampled_half'])
checks=[]
def check(name,condition):
    if not condition: raise AssertionError(name)
    checks.append({'check':name,'status':'PASS'})
check('noise length equals speech; peak=0.01',len(h)==len(x) and np.isclose(np.max(np.abs(h)),.01))
check('linear addition identity',np.array_equal(z,x+h))
check('full convolution length',len(c)==2*len(x)-1)
check('own full FFT convolution agrees with SciPy',np.allclose(lab.convolve_fft(x,h),c,atol=1e-10,rtol=1e-10))
check('unequal-length zero-padding',[11.,22.,3.]==lab.add_signals([1,2,3],[10,20]).tolist())
check('empty and all-zero cases',lab.add_signals([],[]).size==0 and lab.convolve_direct([], [1]).size==0 and np.array_equal(lab.normalize([0,0]),[0,0]))
check('known convolution example',np.array_equal(lab.convolve_direct([1,2,3],[1,-1]),[1,1,1,-3]))
rng=np.random.default_rng(123)
max_direct_error=0.0
for n,m in [(1,1),(1,8),(7,1),(5,8),(31,17),(64,41)]:
    q,r=rng.normal(size=n),rng.normal(size=m)
    ref=np.convolve(q,r)
    direct=lab.convolve_direct(q,r)
    max_direct_error=max(max_direct_error,float(np.max(np.abs(direct-ref))))
    check(f'custom direct and FFT versus NumPy ({n},{m})',np.allclose(direct,ref,atol=1e-12) and np.allclose(lab.convolve_fft(q,r),ref,atol=1e-12))
check('2x and half sample counts',len(up)==2*len(x) and len(down)==(len(x)+1)//2)
check('resampled durations match within one output sample',abs(len(up)/(2*result['fs'])-len(x)/result['fs'])<1e-12 and abs(len(down)/(result['fs']//2)-len(x)/result['fs'])<=2/result['fs'])
check('SNR decreases 20dB per tenfold alpha',np.isclose(result['sweep'][0]['snr_db']-result['sweep'][1]['snr_db'],20))
check('convolution amplitude is linear in alpha',np.allclose(signal.fftconvolve(x,.1*w),10*c,atol=1e-12))
for row in result['files']:
    with wave.open(str(OUT/row['file']),'rb') as wf:
        check(row['file']+' metadata',wf.getnchannels()==1 and wf.getsampwidth()==2 and wf.getframerate()==row['rate_hz'] and wf.getnframes()==row['samples'])
        pcm=np.frombuffer(wf.readframes(wf.getnframes()),dtype='<i2')
        check(row['file']+' no clipping',np.max(np.abs(pcm.astype(np.int32)))<32767)

# 独立频率探针：1kHz应保持频率；6kHz下采样前须被滤除，不能折叠为2kHz。
fs=16000;t=np.arange(fs)/fs
tone=np.sin(2*np.pi*1000*t)
freq_peaks=[]
for values,rate in [(tone,fs),(signal.resample_poly(tone,2,1),32000),(signal.resample_poly(tone,1,2),8000)]:
    freq_peaks.append(float(np.fft.rfftfreq(len(values),1/rate)[np.argmax(np.abs(np.fft.rfft(values)))]))
check('1000Hz preserved at all rates',freq_peaks==[1000.,1000.,1000.])
high=signal.resample_poly(np.sin(2*np.pi*6000*t),1,2)
rejection_db=float(20*np.log10(np.sqrt(np.mean(high[200:-200]**2))/(1/np.sqrt(2))))
check('6000Hz suppressed before 8kHz output',rejection_db < -40)
report={'checks':checks,'total_passed':len(checks),'direct_max_abs_error':max_direct_error,
        'tone_peak_hz':freq_peaks,'six_khz_rejection_db':rejection_db}
(OUT/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(f'PASS: {len(checks)} checks; direct error={max_direct_error:.3g}; 6kHz rejection={rejection_db:.2f}dB')
