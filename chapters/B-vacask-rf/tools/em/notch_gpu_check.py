"""GPU vs CPU check on the openEMS MSL_NotchFilter tutorial: prints notch frequency/depth and wall time."""
import sys, time, re
engine = sys.argv[1]            # gpu | cpu
src = open("/root/openems_src/openEMS/python/Tutorials/MSL_NotchFilter.py").read()
src = src.replace("os.path.join(tempfile.gettempdir(), 'NotchFilter')", "'/root/gpu_t/notch_%s'" % engine)
kw = "engine='gpu'" if engine == "gpu" else "numThreads=4"
src = src.replace("FDTD.Run(Sim_Path, cleanup=True)", "_t0=__import__('time').time(); FDTD.Run(Sim_Path, cleanup=True, %s); print('WALL', __import__('time').time()-_t0)" % kw)
src = src.replace("plt.show()", "i=np.argmin(20*np.log10(abs(s21))); print('NOTCH_GHz', f[i]/1e9, 'DEPTH_dB', 20*np.log10(abs(s21))[i])")
exec(compile(src, "notch", "exec"))
