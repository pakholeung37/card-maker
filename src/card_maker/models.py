from __future__ import annotations

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator


GroupName = Literal["qinglong", "zhuque", "baihu", "xuanwu"]
PublicLayer = Literal["frame", "variant"]


class CanvasConfig(BaseModel):
    width: int = 1800
    height: int = 3000


class TitleBoxConfig(BaseModel):
    x: int
    y: int
    width: int
    height: int
    font_size: int
    fill: str
    stroke_fill: str
    stroke_width: int = 0


class TitleRules(BaseModel):
    max_chars: int = 6


class FontConfig(BaseModel):
    path: str


class OutputConfig(BaseModel):
    format: Literal["png"] = "png"


class ProjectConfig(BaseModel):
    canvas: CanvasConfig
    ratio: str = "3:5"
    title_box: TitleBoxConfig
    title_rules: TitleRules = Field(default_factory=TitleRules)
    font: FontConfig
    output: OutputConfig = Field(default_factory=OutputConfig)


class PublicManifest(BaseModel):
    id: str
    kind: Literal["public"]
    layer: PublicLayer
    title: str
    group: Optional[GroupName] = None
    selected_image: Optional[str] = None
    prompt_file: str = "prompt.md"
    images: List[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_group(self) -> "PublicManifest":
        if self.layer == "frame" and self.group is not None:
            raise ValueError("frame public units must not declare a group")
        if self.layer == "variant" and self.group is None:
            raise ValueError("variant public units must declare a group")
        return self


class CardImageCandidate(BaseModel):
    file: str
    focal_x: float = 0.5
    focal_y: float = 0.5

    @field_validator("focal_x", "focal_y")
    @classmethod
    def validate_focus(cls, value: float) -> float:
        if value < 0 or value > 1:
            raise ValueError("focus values must be between 0 and 1")
        return value


class PublicRefs(BaseModel):
    frame: str
    variant: str


class CardManifest(BaseModel):
    id: str
    kind: Literal["card"]
    title: str
    group: GroupName
    sequence: int
    selected_image: Optional[str] = None
    prompt_file: str = "prompt.md"
    images: List[CardImageCandidate] = Field(default_factory=list)
    public_refs: PublicRefs

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("title must not be empty")
        return value


class CompositionRecord(BaseModel):
    card_id: str
    generated_at: datetime
    output_file: str
    debug_enabled: bool
    text_enabled: bool
    inputs: dict

