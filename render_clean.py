import shutil,pathlib
shutil.rmtree(r'D:\MUSE\render-pkg-parts',ignore_errors=True)
print('cleaned', pathlib.Path(r'D:\MUSE\muse-fengqun-render.zip').stat().st_size)
