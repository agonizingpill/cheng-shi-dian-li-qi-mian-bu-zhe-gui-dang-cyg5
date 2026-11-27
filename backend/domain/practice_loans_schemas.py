from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

_NonEmpty = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]


class AllocatePracticeLoan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: _NonEmpty
    # 工作台按签认样条分簇后选中的折态簇，元素为各簇代表样（crease_samples.code）。
    clusters: Annotated[list[_NonEmpty], Field(min_length=1, max_length=100)]


class ReturnPracticeFlag(BaseModel):
    model_config = ConfigDict(extra="forbid")
    loan: _NonEmpty
    flag: _NonEmpty
