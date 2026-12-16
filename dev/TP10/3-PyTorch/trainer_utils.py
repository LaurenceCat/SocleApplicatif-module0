"""Fonctions d'entraînement PyTorch réutilisables (Régression MLP & Classification CNN)."""

import copy
import matplotlib.pyplot as plt
import mlflow
import torch


def entrainer_modele(
    model: torch.nn.Module,
    train_loader: torch.utils.data.DataLoader,
    val_loader: torch.utils.data.DataLoader,
    loss_fn: torch.nn.Module,
    optimizer: torch.optim.Optimizer,
    device: torch.device,
    epochs: int = 50,
    patience: int = 10,
    min_delta: float = 1e-5,
    log_mlflow: bool = False,
    print_every: int = 10,
) -> tuple[dict[str, list[float]], int]:
    """Entraîne un modèle PyTorch avec validation, EarlyStopping et suivi MLflow optionnel.

    Cette boucle générique fonctionne aussi bien pour la régression (MLP + MSELoss)
    que pour la classification (CNN + CrossEntropyLoss). À la fin de l'entraînement,
    les poids du modèle sont automatiquement restaurés à l'époque ayant obtenu la
    meilleure ``val_loss``.

    Args:
        model (torch.nn.Module): Réseau de neurones PyTorch déjà placé sur ``device``.
        train_loader (DataLoader): DataLoader d'entraînement (idéalement ``shuffle=True``).
        val_loader (DataLoader): DataLoader de validation (``shuffle=False``).
        loss_fn (torch.nn.Module): Fonction de coût à minimiser
            (ex. ``nn.MSELoss()`` ou ``nn.CrossEntropyLoss()``).
        optimizer (torch.optim.Optimizer): Optimiseur relié à ``model.parameters()``
            (ex. ``torch.optim.AdamW(model.parameters(), lr=1e-3)``).
        device (torch.device): Matériel d'exécution (``cuda``, ``mps`` ou ``cpu``).
        epochs (int, optional): Nombre maximal d'époques. Défaut : ``50``.
        patience (int, optional): Nombre d'époques consécutives sans amélioration
            de ``val_loss`` avant de déclencher l'EarlyStopping. Défaut : ``10``.
        min_delta (float, optional): Amélioration minimale de ``val_loss`` requise
            pour être considérée comme un progrès. Défaut : ``1e-5``.
        log_mlflow (bool, optional): Si ``True``, loggue ``train_loss`` et ``val_loss``
            à chaque époque (``step=epoch``) dans le run MLflow actif. Défaut : ``False``.
        print_every (int, optional): Fréquence d'affichage console (en nombre d'époques).
            Défaut : ``10``.

    Returns:
        tuple[dict[str, list[float]], int]: Un tuple ``(history, best_epoch)`` où :
            - ``history`` est un dictionnaire ``{"train_loss": [...], "val_loss": [...]}``
              contenant l'historique des pertes par époque.
            - ``best_epoch`` est le numéro (1-indexé) de la meilleure époque retenue.

    Example:
        >>> history, best_epoch = entrainer_modele(
        ...     model, train_loader, val_loader, nn.MSELoss(), optimizer, device,
        ...     epochs=100, patience=15, log_mlflow=True,
        ... )
    """
    history = {"train_loss": [], "val_loss": []}
    best_val_loss = float("inf")
    best_epoch = 0
    best_state = None
    no_improve = 0

    for epoch in range(1, epochs + 1):
        # --- 1. Phase d'entraînement (gradients actifs + Dropout actif) ---
        model.train()
        train_loss = 0.0
        for X_b, y_b in train_loader:
            X_b, y_b = X_b.to(device), y_b.to(device)

            optimizer.zero_grad()          # 1. Efface les gradients du batch précédent
            y_hat = model(X_b)             # 2. Forward pass
            loss = loss_fn(y_hat, y_b)     # 3. Calcul de la loss
            loss.backward()                # 4. Rétropropagation (calcul des gradients)
            optimizer.step()               # 5. Mise à jour des poids

            train_loss += loss.item() * len(X_b)
        train_loss /= len(train_loader.dataset)

        # --- 2. Phase de validation (sans gradients + Dropout désactivé) ---
        model.eval()
        val_loss = 0.0
        with torch.no_grad():
            for X_b, y_b in val_loader:
                X_b, y_b = X_b.to(device), y_b.to(device)
                val_loss += loss_fn(model(X_b), y_b).item() * len(X_b)
        val_loss /= len(val_loader.dataset)

        history["train_loss"].append(train_loss)
        history["val_loss"].append(val_loss)

        if log_mlflow:
            mlflow.log_metrics({"train_loss": train_loss, "val_loss": val_loss}, step=epoch)

        # --- 3. EarlyStopping & sauvegarde des meilleurs poids en mémoire ---
        if val_loss < best_val_loss - min_delta:
            best_val_loss = val_loss
            best_epoch = epoch
            best_state = copy.deepcopy(model.state_dict())
            no_improve = 0
        else:
            no_improve += 1

        if epoch == 1 or epoch % print_every == 0 or no_improve == patience:
            print(
                f"Epoch {epoch:03d}/{epochs} | "
                f"train_loss={train_loss:.5f} | val_loss={val_loss:.5f}"
            )

        if no_improve >= patience:
            print(f"-> EarlyStopping déclenché à l'époque {epoch} (meilleure époque : {best_epoch})")
            break

    # Restauration des meilleurs poids observés sur la validation
    if best_state is not None:
        model.load_state_dict(best_state)

    return history, best_epoch


def afficher_courbes(
    history: dict[str, list[float]],
    best_epoch: int,
    titre: str = "Courbes de perte (Train vs Val)",
) -> plt.Figure:
    """Trace les courbes d'apprentissage ``train_loss`` et ``val_loss`` par époque.

    Ajoute un repère vertical rouge en pointillés sur ``best_epoch`` pour visualiser
    l'instant optimal retenu par l'EarlyStopping avant un éventuel overfitting.

    Args:
        history (dict[str, list[float]]): Dictionnaire retourné par ``entrainer_modele``
            contenant les clés ``"train_loss"`` et ``"val_loss"``.
        best_epoch (int): Numéro de la meilleure époque (1-indexé) à mettre en évidence.
        titre (str, optional): Titre du graphique.
            Défaut : ``"Courbes de perte (Train vs Val)"``.

    Returns:
        matplotlib.figure.Figure: L'objet Figure généré (réutilisable directement
        avec ``mlflow.log_figure(fig, "courbes_loss.png")``).

    Example:
        >>> fig = afficher_courbes(history, best_epoch, titre="MLP kin8nm")
    """
    epochs_range = range(1, len(history["train_loss"]) + 1)
    fig, ax = plt.subplots(figsize=(8.5, 4))
    ax.plot(epochs_range, history["train_loss"], label="train_loss", linewidth=2)
    ax.plot(epochs_range, history["val_loss"], label="val_loss", linewidth=2)
    ax.axvline(best_epoch, color="#c0392b", linestyle="--", label=f"Meilleur modèle (époque {best_epoch})")
    ax.set_title(titre, fontweight="bold")
    ax.set_xlabel("Époque")
    ax.set_ylabel("Loss")
    ax.legend()
    plt.tight_layout()
    plt.show()
    return fig
