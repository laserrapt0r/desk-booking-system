"""Ausstattungsparameter (Werte je Schreibtisch bzw. Bereich) lesen und schreiben."""
from collections.abc import Collection, Iterable

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..models import ParameterDefinition, ParameterValue


def params_for_desks(db: Session, desk_ids: Iterable[int]) -> dict[int, dict[str, str]]:
    """Parameterwerte vieler Schreibtische mit EINER Abfrage (statt N+1).
    Tische ohne Werte erhalten ein leeres Dict."""
    ids = list(desk_ids)
    result: dict[int, dict[str, str]] = {i: {} for i in ids}
    if ids:
        for v in db.scalars(select(ParameterValue).where(ParameterValue.desk_id.in_(ids))):
            if v.definition:
                result[v.desk_id][v.definition.name] = v.value
    return result


def params_for_rooms(db: Session, room_ids: Iterable[int]) -> dict[int, dict[str, str]]:
    """Parameterwerte vieler Bereiche mit einer Abfrage."""
    ids = list(room_ids)
    result: dict[int, dict[str, str]] = {i: {} for i in ids}
    if ids:
        for v in db.scalars(select(ParameterValue).where(ParameterValue.room_id.in_(ids))):
            if v.definition:
                result[v.room_id][v.definition.name] = v.value
    return result


def desk_params(db: Session, desk_id: int) -> dict[str, str]:
    return params_for_desks(db, [desk_id])[desk_id]


def room_params(db: Session, room_id: int) -> dict[str, str]:
    return params_for_rooms(db, [room_id])[room_id]


def definitions_by_name(db: Session) -> dict[str, ParameterDefinition]:
    return {d.name: d for d in db.scalars(select(ParameterDefinition))}


def apply_param_values(
    db: Session, values: dict[str, str], *, desk_id: int | None = None,
    room_id: int | None = None, delete_empty: bool = True,
    defs: dict[str, ParameterDefinition] | None = None, replace: Collection[str] = (),
) -> None:
    """Setzt Parameterwerte eines Tischs bzw. Bereichs. Unbekannte Parameter
    werden ignoriert. delete_empty=True: leerer Wert entfernt den Eintrag
    (Editor); False: leere Werte werden gespeichert (Import-Verhalten).
    replace: Parameter, deren Wert entfällt, wenn er in values fehlt."""
    defs = defs if defs is not None else definitions_by_name(db)
    dropped = [defs[name].id for name in replace if name in defs and name not in values]
    if dropped:
        db.execute(delete(ParameterValue).where(
            ParameterValue.definition_id.in_(dropped),
            ParameterValue.desk_id == desk_id, ParameterValue.room_id == room_id))
    for name, value in values.items():
        definition = defs.get(name)
        if definition is None:
            continue
        existing = db.scalar(
            select(ParameterValue).where(
                ParameterValue.definition_id == definition.id,
                ParameterValue.desk_id == desk_id,
                ParameterValue.room_id == room_id,
            )
        )
        if value == "" and delete_empty:
            if existing:
                db.delete(existing)
        elif existing:
            existing.value = value
        else:
            db.add(ParameterValue(definition_id=definition.id, desk_id=desk_id, room_id=room_id, value=value))
