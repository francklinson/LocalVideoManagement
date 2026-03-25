from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import Category, Video
from backend.schemas import CategoryCreate, CategoryUpdate, CategoryOut

router = APIRouter(prefix="/api/categories", tags=["categories"])


def _build_tree(categories, parent_id=None):
    tree = []
    for cat in categories:
        if cat.parent_id == parent_id:
            video_count = (
                Video.query.filter(Video.category_id == cat.id).count()
                if hasattr(Video, 'query') else 0
            )
            item = CategoryOut(
                id=cat.id,
                name=cat.name,
                parent_id=cat.parent_id,
                sort_order=cat.sort_order,
                video_count=0,
                children=[],
            )
            item.children = _build_tree(categories, cat.id)
            tree.append(item)
    return tree


@router.get("", response_model=list[CategoryOut])
def list_categories(db: Session = Depends(get_db)):
    categories = db.query(Category).order_by(Category.sort_order, Category.id).all()

    # Count videos for each category
    video_counts = {}
    for cat in categories:
        count = db.query(Video).filter(Video.category_id == cat.id).count()
        video_counts[cat.id] = count

    def build_tree(parent_id=None):
        tree = []
        for cat in categories:
            if cat.parent_id == parent_id:
                item = CategoryOut(
                    id=cat.id,
                    name=cat.name,
                    parent_id=cat.parent_id,
                    sort_order=cat.sort_order,
                    video_count=video_counts.get(cat.id, 0),
                    children=build_tree(cat.id),
                )
                tree.append(item)
        return tree

    return build_tree()


@router.post("", response_model=CategoryOut)
def create_category(data: CategoryCreate, db: Session = Depends(get_db)):
    cat = Category(name=data.name, parent_id=data.parent_id)
    db.add(cat)
    db.commit()
    db.refresh(cat)
    return CategoryOut(
        id=cat.id, name=cat.name, parent_id=cat.parent_id,
        sort_order=cat.sort_order, video_count=0, children=[],
    )


@router.put("/{category_id}", response_model=CategoryOut)
def update_category(category_id: int, data: CategoryUpdate, db: Session = Depends(get_db)):
    cat = db.query(Category).filter(Category.id == category_id).first()
    if not cat:
        raise HTTPException(404, "分类不存在")
    if data.name is not None:
        cat.name = data.name
    if data.parent_id is not None:
        cat.parent_id = data.parent_id
    db.commit()
    db.refresh(cat)
    video_count = db.query(Video).filter(Video.category_id == cat.id).count()
    return CategoryOut(
        id=cat.id, name=cat.name, parent_id=cat.parent_id,
        sort_order=cat.sort_order, video_count=video_count, children=[],
    )


@router.delete("/{category_id}")
def delete_category(category_id: int, db: Session = Depends(get_db)):
    cat = db.query(Category).filter(Category.id == category_id).first()
    if not cat:
        raise HTTPException(404, "分类不存在")
    # Unlink videos from this category
    db.query(Video).filter(Video.category_id == category_id).update({"category_id": None})
    db.delete(cat)
    db.commit()
    return {"message": "已删除"}
