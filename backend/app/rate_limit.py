from collections import OrderedDict
from threading import Lock
from time import monotonic

class RateLimiter:
    def __init__(self,limit,window,max_keys=4096,clock=monotonic):
        self.limit=limit
        self.window=window
        self.max_keys=max_keys
        self.clock=clock
        self.entries=OrderedDict()
        self.lock=Lock()

    def allow(self,key):
        with self.lock:
            now=self.clock()
            while self.entries and next(iter(self.entries.values()))[0]+self.window<=now:
                self.entries.popitem(last=False)
            if key not in self.entries:
                if len(self.entries)>=self.max_keys:
                    return False
                self.entries[key]=(now,1)
                return True
            start,count=self.entries[key]
            if count>=self.limit:
                return False
            self.entries[key]=(start,count+1)
            return True
