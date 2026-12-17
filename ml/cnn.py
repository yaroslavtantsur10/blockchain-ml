import torch
from torch import nn


class PhotoCNN(nn.Module):

    def __init__(self, outputs):
        super().__init__()

        layers = []
        channels = 3

        for filters in [16, 32, 64]:
            layers.extend([
                nn.Conv2d(
                    channels, filters,
                    kernel_size=3,
                    padding=1
                ),
                nn.BatchNorm2d(filters),
                nn.ReLU(),
                nn.MaxPool2d(2)
            ])

            channels = filters

        self.features = nn.Sequential(*layers)

        self.head = nn.Sequential(
            nn.AdaptiveAvgPool2d((4, 4)),
            nn.Flatten(),
            nn.Linear(64 * 4 * 4, 128),
            nn.ReLU(),
            nn.Dropout(0.2),
            nn.Linear(128, outputs)
        )

    def forward(self, x):
        return self.head(self.features(x))
