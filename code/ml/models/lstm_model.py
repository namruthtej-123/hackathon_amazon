"""PyTorch LSTM model for sequential railway delay propagation."""

from __future__ import annotations

from pathlib import Path
import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset


class RailwayDelayLSTM(nn.Module):
    """2-layer LSTM followed by a linear regression head."""

    def __init__(self, input_size: int, hidden_size: int = 64, num_layers: int = 2, dropout: float = 0.2):
        super().__init__()
        self.lstm = nn.LSTM(
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0.0,
        )
        self.head = nn.Sequential(
            nn.Linear(hidden_size, 32),
            nn.ReLU(),
            nn.Linear(32, 1),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        out, _ = self.lstm(x)
        last_hidden = out[:, -1, :]
        return self.head(last_hidden).squeeze(-1)


def train_lstm(
    X_train: np.ndarray,
    y_train: np.ndarray,
    epochs: int = 20,
    batch_size: int = 64,
    lr: float = 1e-3,
) -> RailwayDelayLSTM:
    """Train the PyTorch LSTM model on 3D sequence tensors."""
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = RailwayDelayLSTM(input_size=X_train.shape[2]).to(device)

    dataset = TensorDataset(torch.from_numpy(X_train), torch.from_numpy(y_train))
    loader = DataLoader(dataset, batch_size=batch_size, shuffle=True)

    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    criterion = nn.MSELoss()

    model.train()
    for epoch in range(epochs):
        total_loss = 0.0
        for bx, by in loader:
            bx, by = bx.to(device), by.to(device)
            optimizer.zero_grad()
            preds = model(bx)
            loss = criterion(preds, by)
            loss.backward()
            optimizer.step()
            total_loss += loss.item() * len(bx)

        if (epoch + 1) % 5 == 0 or epoch == 0:
            avg_loss = total_loss / len(dataset)
            print(f"  [LSTM] Epoch {epoch + 1:02d}/{epochs} - Train MSE: {avg_loss:.4f}")

    return model


def predict_lstm(model: RailwayDelayLSTM, X: np.ndarray) -> np.ndarray:
    """Run inference with a trained PyTorch LSTM model."""
    device = next(model.parameters()).device
    model.eval()
    with torch.no_grad():
        tensor_x = torch.from_numpy(X).to(device)
        preds = model(tensor_x).cpu().numpy()
    return np.clip(preds, 0.0, None)


def save_lstm(model: RailwayDelayLSTM, path: str | Path) -> None:
    """Save trained LSTM state_dict and input_size."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"state_dict": model.state_dict(), "input_size": model.lstm.input_size}, str(path))


def load_lstm(path: str | Path) -> RailwayDelayLSTM:
    """Load trained LSTM model from disk."""
    checkpoint = torch.load(str(path), map_location="cpu", weights_only=True)
    model = RailwayDelayLSTM(input_size=checkpoint["input_size"])
    model.load_state_dict(checkpoint["state_dict"])
    model.eval()
    return model
