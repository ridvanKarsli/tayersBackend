from __future__ import annotations

from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from tayers_analysis.shared.domain.geo import BoundingBox

Ratio = Annotated[float, Field(ge=0.0, le=1.0)]
PositiveFloat = Annotated[float, Field(gt=0.0)]
PositiveInt = Annotated[int, Field(gt=0)]
NonEmptyStrList = Annotated[list[str], Field(min_length=1)]
HttpsUrl = Annotated[str, Field(pattern=r"^https://\S+$")]


class FrozenModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class BoundingBoxConfig(FrozenModel):
    min_lon: float
    min_lat: float
    max_lon: float
    max_lat: float

    @model_validator(mode="after")
    def _is_valid_box(self) -> Self:
        self.to_domain()  # Domain kuralları tek yerde: geçersizse ValueError.
        return self

    def to_domain(self) -> BoundingBox:
        return BoundingBox(self.min_lon, self.min_lat, self.max_lon, self.max_lat)
