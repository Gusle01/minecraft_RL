def diagnose():
    import torch

    print("PyTorch", torch.__version__, "CUDA", torch.version.cuda)
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA 장치를 사용할 수 없습니다")
    device = torch.cuda.get_device_properties(0)
    print(device.name, device.total_memory // 2**20, "MiB")
    layer = torch.nn.Conv2d(3, 32, 8, stride=4, device="cuda")
    batch = torch.rand(8, 3, 96, 96, device="cuda")
    loss = layer(batch).square().mean()
    loss.backward()
    torch.cuda.synchronize()
    if not torch.isfinite(layer.weight.grad).all() or layer.weight.grad.norm().item() == 0:
        raise RuntimeError("기울기 검증 실패")
    print("GPU 합성곱 순전파 및 역전파 성공")
