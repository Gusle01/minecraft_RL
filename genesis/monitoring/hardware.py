import time
import psutil
import pynvml as nv


class Hardware:
    def __init__(self):
        self.handle = None
        self.updated = 0
        self.values = {}
        try:
            nv.nvmlInit()
            self.handle = nv.nvmlDeviceGetHandleByIndex(0)
        except nv.NVMLError:
            pass

    def read(self):
        if time.monotonic() - self.updated < 1:
            return self.values
        self.updated = time.monotonic()
        result = dict(cpu=psutil.cpu_percent(), ram=psutil.virtual_memory().percent)
        if self.handle:
            try:
                mem = nv.nvmlDeviceGetMemoryInfo(self.handle)
                result.update(gpu=nv.nvmlDeviceGetUtilizationRates(self.handle).gpu,
                              vram=mem.used // 2**20, capacity=mem.total // 2**20,
                              temp=nv.nvmlDeviceGetTemperature(self.handle, nv.NVML_TEMPERATURE_GPU))
            except nv.NVMLError:
                pass
        self.values = result
        return result
