import sys, os, glob, shutil, site
dst = sys.argv[1]
dirs = site.getsitepackages() + [site.getusersitepackages()]
n = 0
for d in dirs:
    for f in glob.glob(os.path.join(d, "nvidia", "*", "bin", "*.dll")):
        shutil.copy(f, dst)
        n += 1
print("Da chep %d file DLL CUDA" % n)
