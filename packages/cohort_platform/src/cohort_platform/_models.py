from pydantic import BaseModel


class RunResult(BaseModel):
    id: int
    output: str
