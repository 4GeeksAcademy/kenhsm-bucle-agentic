from __future__ import annotations

import csv
from pathlib import Path
from typing import List

from fastapi import FastAPI, HTTPException, Query, status
from pydantic import BaseModel, Field

app = FastAPI(title="Inventory API", version="1.0.0")

DATA_FILE = Path(__file__).resolve().parent.parent / "products.csv"
CSV_HEADERS = ["id", "name", "quantity", "unit"]


class Product(BaseModel):
    id: int
    name: str
    quantity: int
    unit: str


class ProductCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    quantity: int = Field(ge=0)
    unit: str = Field(min_length=1, max_length=40)


class StockDelta(BaseModel):
    delta: int


def _ensure_data_file() -> None:
    if DATA_FILE.exists():
        return

    with DATA_FILE.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=CSV_HEADERS)
        writer.writeheader()


def _read_products() -> List[dict]:
    _ensure_data_file()
    with DATA_FILE.open("r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        rows = list(reader)

    products: List[dict] = []
    for row in rows:
        products.append(
            {
                "id": int(row["id"]),
                "name": row["name"],
                "quantity": int(row["quantity"]),
                "unit": row["unit"],
            }
        )
    return products


def _write_products(products: List[dict]) -> None:
    with DATA_FILE.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=CSV_HEADERS)
        writer.writeheader()
        for product in products:
            writer.writerow(product)


@app.get("/inventory", response_model=List[Product])
def list_inventory() -> List[Product]:
    products = _read_products()
    return [Product(**product) for product in products]


@app.post("/inventory", response_model=Product, status_code=status.HTTP_201_CREATED)
def create_product(payload: ProductCreate) -> Product:
    products = _read_products()

    duplicate = next(
        (
            product
            for product in products
            if product["name"].strip().lower() == payload.name.strip().lower()
            and product["unit"].strip().lower() == payload.unit.strip().lower()
        ),
        None,
    )
    if duplicate is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A product with the same name and unit already exists.",
        )

    next_id = max((product["id"] for product in products), default=0) + 1
    new_product = {
        "id": next_id,
        "name": payload.name.strip(),
        "quantity": payload.quantity,
        "unit": payload.unit.strip(),
    }
    products.append(new_product)
    _write_products(products)

    return Product(**new_product)


@app.patch("/inventory/{product_id}", response_model=Product)
def update_stock(product_id: int, payload: StockDelta) -> Product:
    products = _read_products()

    product = next((item for item in products if item["id"] == product_id), None)
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with id={product_id} was not found.",
        )

    updated_quantity = product["quantity"] + payload.delta
    if updated_quantity < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Stock update rejected: resulting quantity cannot be negative. "
                f"Current={product['quantity']}, delta={payload.delta}."
            ),
        )

    product["quantity"] = updated_quantity
    _write_products(products)

    return Product(**product)


@app.get("/inventory/alerts", response_model=List[Product])
def low_stock_alerts(threshold: int = Query(default=10, ge=0)) -> List[Product]:
    products = _read_products()
    low_stock = [product for product in products if product["quantity"] < threshold]
    return [Product(**product) for product in low_stock]
