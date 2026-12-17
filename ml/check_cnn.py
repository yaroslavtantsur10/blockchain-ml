import torch

from torch import nn
from torch.utils.data import DataLoader

from cnn import PhotoCNN
from cnn_dataset import PhotoDataset

torch.manual_seed(42)

device = torch.device(
    "cuda" if torch.cuda.is_available()
    else "cpu"
)

print("Device:", device)

if device.type == "cuda":
    print("GPU:", torch.cuda.get_device_name(0))

for task, outputs in [
    ("category", 6),
    ("tags", 8),
    ("quality", 1)
]:
    print("\nTASK:", task)

    dataset = PhotoDataset(task, "train")

    loader = DataLoader(
        dataset,
        batch_size=32,
        shuffle=False,
        num_workers=0
    )

    x, y = next(iter(loader))

    x = x.to(device)
    y = y.to(device)

    if device.type == "cuda":
        torch.cuda.reset_peak_memory_stats()

    model = PhotoCNN(outputs).to(device)

    optimizer = torch.optim.Adam(
        model.parameters(), lr=0.001
    )

    optimizer.zero_grad()

    prediction = model(x)

    if task == "category":
        loss = nn.CrossEntropyLoss()(
            prediction, y
        )

    elif task == "tags":
        loss = nn.BCEWithLogitsLoss()(
            prediction, y
        )

    else:
        prediction = prediction.squeeze(1).sigmoid()

        loss = nn.MSELoss()(
            prediction, y
        )

    assert torch.isfinite(loss).item()

    loss.backward()
    optimizer.step()

    print("Training samples:", len(dataset))
    print("Input shape:", tuple(x.shape))
    print("Output shape:", tuple(prediction.shape))
    print("Target shape:", tuple(y.shape))
    print("Loss:", loss.item())

    print(
        "Parameters:",
        sum(p.numel() for p in model.parameters())
    )

    if device.type == "cuda":
        print(
            "Peak allocated VRAM MB:",
            round(
                torch.cuda.max_memory_allocated()
                / 1024 ** 2, 2
            )
        )

    print("FORWARD AND BACKWARD PASSED")

    del model, optimizer, x, y, prediction, loss

    if device.type == "cuda":
        torch.cuda.empty_cache()

print("\nALL CNN CHECKS PASSED")
