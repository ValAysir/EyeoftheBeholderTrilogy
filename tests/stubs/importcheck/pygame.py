# Minimal stand-in for pygame, enough to execute renderer code paths.
class _Obj:
    def __init__(self, *a, **k): self.a=a
    def __getattr__(self, n): return lambda *a, **k: _Obj()
    def get_height(self): return 20
    def get_width(self): return 100
    def get_size(self): return (1278, 600)
    def __iter__(self): return iter([])
class Rect(_Obj):
    def __init__(self, *a): self.topleft=self.topright=self.bottomleft=self.bottomright=(0,0)
class Vector2:
    def __init__(self,*a): self.v=a
    def __add__(s,o): return s
    def __sub__(s,o): return s
    def __mul__(s,o): return s
class font:
    Font=_Obj
class image:
    @staticmethod
    def frombytes(b,size,fmt): assert len(b)==size[0]*size[1]; return _Obj()
class transform:
    @staticmethod
    def scale(s,size): return _Obj()
class draw:
    rect=polygon=line=staticmethod(lambda *a,**k: None)
Surface=_Obj
class mouse:
    set_visible=staticmethod(lambda v: None)
    get_pos=staticmethod(lambda: (100,100))
