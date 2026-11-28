"""Phase C, étape 7 : le « formulaire type » d'un livre (Pydantic 1.10, seule version utilisable sur ce poste)."""
from datetime import datetime

from pydantic import BaseModel, Field, HttpUrl


class Livre(BaseModel):
    isbn: str = Field(..., regex=r"^97[89]-\d{1,5}-\d{1,7}-\d{1,7}-\d$")   # ex. 978-2-2769-5337-0
    titre: str = Field(..., min_length=1)
    auteur: str = Field(..., min_length=1)
    categorie: str = Field(..., min_length=1)
    parution: str
    prix: int = Field(..., gt=0)                  # strictement positif (FCFA)
    note: int = Field(..., ge=1, le=5)            # entre 1 et 5
    stock: int = Field(..., ge=0)                 # 0 = rupture de stock
    url: HttpUrl
    jeton: str = Field(..., min_length=8)         # jeton de contrôle de la fiche
    collecte_le: datetime
