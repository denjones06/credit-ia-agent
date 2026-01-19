print("TRAIN_PD STARTED")

import sys
print("PYTHON:", sys.executable)

import pandas as pd
import numpy as np

from sklearn.model_selection import train_test_split
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

CSV_PATH = "data/processed/loan_sample.csv"
TARGET = "Default"

# Columnas que NO deben entrar como features (IDs / identificadores)
ID_FEATURES = ["case_id", "LoanID"]

def main():
    print("Loading:", CSV_PATH)
    df = pd.read_csv(CSV_PATH)
    print("Loaded rows:", len(df), "cols:", len(df.columns))

    # Asegurar case_id (solo para identificar casos, no para el modelo)
    if "case_id" not in df.columns:
        df.insert(0, "case_id", np.arange(len(df)).astype(str))

    if TARGET not in df.columns:
        raise ValueError(f"Target '{TARGET}' not found in columns: {df.columns.tolist()}")

    y = df[TARGET].astype(int)

    # X con todas las columnas menos el target
    X = df.drop(columns=[TARGET])

    # Guardamos IDs para devolverlos al final (sin usarlos como features)
    id_keep = [c for c in ID_FEATURES if c in X.columns]
    X_ids = X[id_keep].copy() if id_keep else None

    # Features reales para el modelo (excluye IDs)
    X_feat = X.drop(columns=id_keep) if id_keep else X.copy()

    # Identificar columnas categóricas y numéricas
    cat_cols = X_feat.select_dtypes(include=["object"]).columns.tolist()
    num_cols = [c for c in X_feat.columns if c not in cat_cols]

    print("ID cols excluded from model:", id_keep)
    print("cat_cols:", cat_cols)
    print("num_cols:", num_cols)

    # Split estratificado sobre features (sin IDs)
    X_train, X_test, y_train, y_test = train_test_split(
        X_feat, y, test_size=0.25, random_state=42, stratify=y
    )

    numeric_transformer = Pipeline(steps=[
        ("imputer", SimpleImputer(strategy="median"))
    ])

    categorical_transformer = Pipeline(steps=[
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("onehot", OneHotEncoder(drop="first", handle_unknown="ignore", sparse_output=False))
    ])

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", numeric_transformer, num_cols),
            ("cat", categorical_transformer, cat_cols),
        ],
        remainder="drop"
    )

    model = Pipeline(steps=[
        ("preprocess", preprocessor),
        ("clf", LogisticRegression(max_iter=500, solver="liblinear"))
    ])

    print("Training...")
    model.fit(X_train, y_train)

    # Probabilidades (PD)
    pd_test = model.predict_proba(X_test)[:, 1]
    auc = roc_auc_score(y_test, pd_test)
    print(f"Test ROC-AUC: {auc:.4f}")

    # Output final: queremos features originales + IDs + PD
    # Importante: para la app y el agente, conviene tener las columnas originales (incluyendo IDs)
    # Reconstruimos X_test en términos del df original:
    # Usamos el índice de X_test para recuperar filas originales en X (que incluye IDs).
    out = X.loc[X_test.index].copy()

    out["PD"] = pd_test
    out["risk_band"] = pd.cut(
        out["PD"], bins=[-np.inf, 0.10, 0.25, np.inf],
        labels=["LOW", "MEDIUM", "HIGH"]
    ).astype(str)

    # Para evaluación interna (NO lo uses en la app)
    out["_Default_for_eval_only"] = y_test.loc[X_test.index].values if hasattr(y_test, "loc") else y_test.values

    out_path = "data/processed/cases_with_pd.csv"
    print("Saving to:", out_path)
    out.to_csv(out_path, index=False)
    print("Saved OK.")

if __name__ == "__main__":
    main()
