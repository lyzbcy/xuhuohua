"""Fit the native window using physical work-area coordinates, including negative origins."""

DEFAULT = (1120, 760)
MINIMUM = (720, 460)


def fit(area, dpi, requested=None, position=None):
    """Return (x,y,w,h,min_w,min_h) in the same units as the native work area."""
    left, top, width, height = area
    scale = max(1, dpi) / 96
    # Keep breathing room when opening, but do not shrink a user-sized window.
    margin = round(8 * scale)
    limits = (max(1, width), max(1, height))
    preferred = (round(DEFAULT[0]*scale), round(DEFAULT[1]*scale))
    mins = tuple(min(cap, max(1, round(size*scale))) for cap, size in zip(limits, MINIMUM))
    if requested is None:
        requested = tuple(min(sz, cap-2*margin) for sz, cap in zip(preferred, limits))
    w, h = (max(low, min(cap, int(sz))) for low, cap, sz in zip(mins, limits, requested))
    x, y = position if position is not None else (left+(width-w)//2, top+(height-h)//2)
    return max(left, min(x, left+width-w)), max(top, min(y, top+height-h)), w, h, *mins


def attach(window, logger):
    """Called synchronously from pywebview's before_show, on the WinForms thread."""
    import ctypes
    from System import Action
    from System.Drawing import Size, Rectangle
    from System.Windows.Forms import FormStartPosition, FormWindowState, Screen, Timer, Control, MouseButtons

    form = window.native
    get_dpi = getattr(ctypes.windll.user32, "GetDpiForWindow", None)
    if get_dpi:
        get_dpi.argtypes = [ctypes.c_void_p]
        get_dpi.restype = ctypes.c_uint
    previous = None

    def sync(initial=False, logical=None):
        nonlocal previous
        if form.IsDisposed or form.WindowState != FormWindowState.Normal:
            previous = None
            return
        if not initial and logical is None and (not form.Visible or Control.MouseButtons != getattr(MouseButtons, 'None')):
            return
        screen = Screen.PrimaryScreen if initial else Screen.FromControl(form)
        work = screen.WorkingArea
        area = work.Left, work.Top, work.Width, work.Height
        if min(area[2:]) <= 0:
            return
        dpi = (get_dpi(form.Handle.ToInt64()) if get_dpi else None) or 96
        current = form.Left, form.Top, form.Width, form.Height
        if not initial and logical is None and previous == (area, dpi, current):
            return
        if logical is not None:
            requested = tuple(round(size*dpi/96) for size in logical)
        else:
            requested = None if initial else current[2:]
        x, y, w, h, mw, mh = fit(area, dpi, requested, None if initial else current[:2])
        if initial:
            form.StartPosition = FormStartPosition.Manual
        if (form.MinimumSize.Width, form.MinimumSize.Height) != (mw, mh):
            form.MinimumSize = Size(mw, mh)
        if (form.Left, form.Top, form.Width, form.Height) != (x, y, w, h):
            form.Bounds = Rectangle(x, y, w, h)
        previous = (area, dpi, (x, y, w, h))
        if initial:
            logger.info(f"[窗口] DPI={dpi} 工作区={area} 窗口={(x,y,w,h)} 下限={(mw,mh)}", source="app")

    # Work area can change without a DPI event (taskbar, RDP, monitor unplug).
    timer = Timer()
    timer.Interval = 450

    def tick(*_):
        try:
            sync()
        except Exception as exc:
            timer.Stop()
            logger.warn(f"[窗口] 工作区检测暂停 {exc}", source="app")

    def visibility(*_):
        if form.Visible:
            tick()
            timer.Start()
        else:
            timer.Stop()

    def closed(*_):
        timer.Stop()
        timer.Dispose()

    def resize(width, height):
        if not form.IsDisposed:
            form.Invoke(Action(lambda: sync(logical=(width, height))))

    sync(initial=True)
    timer.Tick += tick
    form.VisibleChanged += visibility
    form.ResizeEnd += tick
    form.FormClosed += closed
    return resize
