import os
import re
from datetime import datetime

import pandas as pd


class ExcelStorage:
    def __init__(self, excel_file: str) -> None:
        self.excel_file = excel_file
        self.columns = ["Fecha", "Descripción", "Monto", "Total"]

    def parse_amount(self, text: str) -> float:
        raw = text.strip().lower()
        raw = raw.replace("$", "")
        raw = raw.replace("s/", "")
        raw = raw.replace("soles", "")
        raw = raw.replace("pesos", "")
        raw = raw.replace("usd", "")
        raw = raw.replace("dólares", "")
        raw = raw.replace("dolores", "")
        raw = raw.replace(" ", "")

        if raw.count(",") > 1 and raw.count(".") == 0:
            raw = raw.replace(",", "")
        elif raw.count(".") > 1 and raw.count(",") == 0:
            raw = raw.replace(".", "")
        elif raw.count(",") == 1 and raw.count(".") == 1:
            if raw.find(",") > raw.find("."):
                raw = raw.replace(".", "").replace(",", ".")
            else:
                raw = raw.replace(",", "")
        else:
            raw = raw.replace(".", "").replace(",", ".")

        return float(raw)

    def _add_total_column(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        total_values = df["Monto"].where(
            (df["Descripción"] != "Sin descripción") | (df["Monto"] < 0),
            0.0,
        )
        df["Total"] = total_values.cumsum()
        return df

    def save_gasto(self, description: str, amount: float) -> None:
        row = {
            "Fecha": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "Descripción": description,
            "Monto": amount,
        }

        if os.path.exists(self.excel_file):
            df = pd.read_excel(self.excel_file)
            df = pd.concat([df, pd.DataFrame([row])], ignore_index=True)
        else:
            df = pd.DataFrame([row])

        df = self._add_total_column(df)
        df.to_excel(self.excel_file, index=False)

    def adjust_last_matching(self, description: str, amount: float) -> bool:
        if not os.path.exists(self.excel_file):
            return False

        df = pd.read_excel(self.excel_file)
        mask = df["Descripción"].astype(str).str.contains(description, case=False, na=False)
        if not mask.any():
            return False

        last_index = df[mask].last_valid_index()
        if last_index is None:
            return False

        df.at[last_index, "Monto"] = float(df.at[last_index, "Monto"]) + amount
        df = self._add_total_column(df)
        df.to_excel(self.excel_file, index=False)
        return True

    def get_total(self) -> float:
        if not os.path.exists(self.excel_file):
            return 0.0

        df = pd.read_excel(self.excel_file)
        if "Total" not in df.columns:
            df = self._add_total_column(df)
            df.to_excel(self.excel_file, index=False)

        return float(df["Total"].iat[-1])

    def read_all(self) -> list[dict[str, object]]:
        if not os.path.exists(self.excel_file):
            return []

        df = pd.read_excel(self.excel_file)
        return df.to_dict(orient="records")

    def clear(self) -> None:
        if os.path.exists(self.excel_file):
            os.remove(self.excel_file)
