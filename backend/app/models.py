from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    Table,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base
from .i18n import tr

user_roles = Table(
    "user_roles",
    Base.metadata,
    Column("user_id", ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("role_id", ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    # AD/LDAP: eindeutige Zuordnung über die UUID/GUID; UPN als Anmeldename
    ldap_uuid: Mapped[str | None] = mapped_column(String(255), unique=True, index=True, nullable=True)
    upn: Mapped[str] = mapped_column(String(255), default="")
    display_name: Mapped[str] = mapped_column(String(255))
    first_name: Mapped[str] = mapped_column(String(255), default="")
    last_name: Mapped[str] = mapped_column(String(255), default="")
    email: Mapped[str] = mapped_column(String(255), default="")
    language: Mapped[str] = mapped_column(String(8), default="", server_default="")  # leer = Voreinstellung
    password_hash: Mapped[str | None] = mapped_column(String(512), nullable=True)
    # Hash des geheimen Kalenderlinks (None = kein Abo eingerichtet)
    calendar_token: Mapped[str | None] = mapped_column(String(64), unique=True, index=True, nullable=True)
    auth_source: Mapped[str] = mapped_column(String(16), default="local")  # local | ldap
    # JSON-Liste der Rollennamen, die bei der letzten Anmeldung aus AD-Gruppen
    # gemappt wurden (inkl. Standardrolle als Fallback). Nur diese Rollen werden
    # beim naechsten Login synchronisiert - manuell zugewiesene bleiben erhalten.
    ad_role_names: Mapped[str] = mapped_column(Text, default="[]")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    roles: Mapped[list["Role"]] = relationship(secondary=user_roles, lazy="selectin")

    @property
    def permissions(self) -> set[str]:
        perms: set[str] = set()
        for role in self.roles:
            perms.update(p.permission for p in role.permissions)
        return perms

    @property
    def forced_language(self) -> str:
        """Von einer Rolle vorgegebene Sprache, sonst leer. Geben mehrere Rollen verschiedene
        vor, gilt die der alphabetisch ersten Rolle."""
        forced = [r for r in self.roles if r.language]
        return min(forced, key=lambda r: r.name.casefold()).language if forced else ""

    @property
    def preferred_language(self) -> str:
        """Vorgegebene, sonst selbst gewählte Sprache; leer = Voreinstellung."""
        return self.forced_language or self.language

    def has_perm(self, perm: str) -> bool:
        return perm in self.permissions

    def has_any_admin_perm(self) -> bool:
        return any(p.startswith("admin.") for p in self.permissions)

    def has_all_admin_perms(self) -> bool:
        """Volladministrator: besitzt sämtliche admin.*-Berechtigungen
        (im Unterschied zum Fachadmin mit nur einzelnen Admin-Rechten)."""
        return {"admin.rooms", "admin.users", "admin.settings"} <= self.permissions


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), unique=True)
    description: Mapped[str] = mapped_column(String(512), default="")
    is_system: Mapped[bool] = mapped_column(Boolean, default=False)
    language: Mapped[str] = mapped_column(String(8), default="", server_default="")  # leer = nicht vorgeben

    permissions: Mapped[list["RolePermission"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin"
    )


class RolePermission(Base):
    __tablename__ = "role_permissions"
    __table_args__ = (UniqueConstraint("role_id", "permission"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id", ondelete="CASCADE"))
    permission: Mapped[str] = mapped_column(String(64))


class AdGroupMapping(Base):
    __tablename__ = "ad_group_mappings"

    id: Mapped[int] = mapped_column(primary_key=True)
    group_dn: Mapped[str] = mapped_column(String(512))
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id", ondelete="CASCADE"))

    role: Mapped["Role"] = relationship(lazy="selectin")


class Location(Base):
    """Standort (z. B. Gebäude/Adresse); enthält Stockwerke."""
    __tablename__ = "locations"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), default="Standort")
    address: Mapped[str] = mapped_column(Text, default="")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    # Land und Region bestimmen die angezeigten Feiertage, die Zeitzone „jetzt“ und „heute“;
    # leer = wie in den Einstellungen bzw. Zeitzone der Installation
    country: Mapped[str] = mapped_column(String(2), default="", server_default="")
    region: Mapped[str] = mapped_column(String(32), default="", server_default="")
    timezone: Mapped[str] = mapped_column(String(64), default="", server_default="")

    floors: Mapped[list["Floor"]] = relationship(
        back_populates="location", cascade="all, delete-orphan", lazy="selectin",
        order_by="Floor.sort_order",
    )


class ObjectType(Base):
    """Eigene Objektart für den Raumplan (object_types.py)."""
    __tablename__ = "object_types"

    key: Mapped[str] = mapped_column(String(32), primary_key=True)  # Typ der Layout-Elemente: custom:…
    name: Mapped[str] = mapped_column(String(100))
    w: Mapped[int] = mapped_column(Integer)  # Zentimeter
    h: Mapped[int] = mapped_column(Integer)
    hover: Mapped[bool] = mapped_column(Boolean)
    furniture: Mapped[bool] = mapped_column(Boolean)  # darf andere Einrichtung nicht überlappen
    color: Mapped[str] = mapped_column(String(16))  # Fläche, solange kein Bild hinterlegt ist
    image: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True, deferred=True)  # PNG
    image_hash: Mapped[str] = mapped_column(String(16), default="")


class Floor(Base):
    """Stockwerk eines Standorts; Name frei wählbar, Reihenfolge sortierbar."""
    __tablename__ = "floors"

    id: Mapped[int] = mapped_column(primary_key=True)
    location_id: Mapped[int] = mapped_column(ForeignKey("locations.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(255), default="Stockwerk")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    location: Mapped["Location"] = relationship(back_populates="floors")


class Room(Base):
    __tablename__ = "rooms"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    room_number: Mapped[str] = mapped_column(String(64), unique=True)
    description: Mapped[str] = mapped_column(Text, default="")
    floor_id: Mapped[int | None] = mapped_column(
        ForeignKey("floors.id", ondelete="SET NULL"), nullable=True
    )
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    # Layout: {"width": int, "height": int, "elements": [{id,type,x,y,w,h,rotation,text,color,points,beamer}]}
    layout: Mapped[dict] = mapped_column(JSONB, default=dict)
    # Unveröffentlichter Editor-Entwurf ({layout, desks, room_params}); None = keiner
    draft: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    # Zählt jede Änderung an layout/draft: erkennt im Editor, dass zwischenzeitlich
    # jemand anderes gespeichert hat
    revision: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    floor: Mapped["Floor | None"] = relationship(lazy="selectin")
    desks: Mapped[list["Desk"]] = relationship(
        back_populates="room", cascade="all, delete-orphan", lazy="selectin"
    )


class Desk(Base):
    __tablename__ = "desks"
    __table_args__ = (UniqueConstraint("room_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(255))
    desk_type: Mapped[str] = mapped_column(String(16), default="desk")  # desk | meeting
    x: Mapped[float] = mapped_column(Float, default=100)
    y: Mapped[float] = mapped_column(Float, default=100)
    w: Mapped[float] = mapped_column(Float, default=120)
    h: Mapped[float] = mapped_column(Float, default=70)
    rotation: Mapped[float] = mapped_column(Float, default=0)
    color: Mapped[str] = mapped_column(String(16), default="#d9c8a9")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # Fester Arbeitsplatz: dauerhaft einem Benutzer zugewiesen (nicht frei buchbar)
    assigned_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    room: Mapped["Room"] = relationship(back_populates="desks")
    assigned_user: Mapped["User | None"] = relationship(lazy="selectin")


class ParameterDefinition(Base):
    __tablename__ = "parameter_definitions"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), unique=True)
    applies_to: Mapped[str] = mapped_column(String(8), default="desk")  # desk | room | both
    value_type: Mapped[str] = mapped_column(String(8), default="text")  # int | bool | text


class ParameterValue(Base):
    __tablename__ = "parameter_values"
    __table_args__ = (
        UniqueConstraint("definition_id", "room_id"),
        UniqueConstraint("definition_id", "desk_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    definition_id: Mapped[int] = mapped_column(
        ForeignKey("parameter_definitions.id", ondelete="CASCADE")
    )
    room_id: Mapped[int | None] = mapped_column(
        ForeignKey("rooms.id", ondelete="CASCADE"), nullable=True
    )
    desk_id: Mapped[int | None] = mapped_column(
        ForeignKey("desks.id", ondelete="CASCADE"), nullable=True
    )
    value: Mapped[str] = mapped_column(String(255), default="")

    definition: Mapped["ParameterDefinition"] = relationship(lazy="selectin")


class Booking(Base):
    __tablename__ = "bookings"

    id: Mapped[int] = mapped_column(primary_key=True)
    desk_id: Mapped[int] = mapped_column(ForeignKey("desks.id", ondelete="CASCADE"), index=True)
    # Nutzer, für den gebucht wurde (None bei externer Person)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    external_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # Wer die Buchung angelegt hat
    booked_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    start_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    end_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    is_full_day: Mapped[bool] = mapped_column(Boolean, default=False)
    # Gemeinsam angelegte Serie: ID ihrer ersten Buchung (None = Einzelbuchung)
    series_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(16), default="active")  # active | cancelled
    reminder_sent: Mapped[bool] = mapped_column(Boolean, default=False)
    # Automatische Anwesenheitsanzeige (Privacy by default: aus)
    auto_presence: Mapped[bool] = mapped_column(Boolean, default=False)
    auto_presence_hour: Mapped[int] = mapped_column(Integer, default=8)
    auto_presence_done: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    desk: Mapped["Desk"] = relationship(lazy="joined")
    user: Mapped["User | None"] = relationship(foreign_keys=[user_id], lazy="joined")
    booked_by: Mapped["User | None"] = relationship(foreign_keys=[booked_by_id], lazy="joined")

    def booked_for_label(self) -> str:
        if self.external_name:
            return self.external_name
        if self.user:
            return self.user.display_name
        return tr("Unbekannt")


class Setting(Base):
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value: Mapped[str] = mapped_column(Text)  # JSON-kodiert


class SessionRecord(Base):
    __tablename__ = "sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    csrf_token: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)

    user: Mapped["User"] = relationship(lazy="joined")


class LoginFailure(Base):
    __tablename__ = "login_failures"

    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(255), index=True)  # "u:<name>" oder "ip:<addr>"
    at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, index=True)


class Presence(Base):
    """Anwesenheitsliste – bewusst OHNE Verlauf: je Benutzer existiert höchstens
    eine Zeile mit dem aktuellen Zustand; beim Ausbuchen bzw. am Tagesende wird
    die Zeile gelöscht (Privacy by default)."""
    __tablename__ = "presence"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    room_number: Mapped[str] = mapped_column(String(64), default="")
    # Nur der TAG (0:00 Uhr) für die tägliche Leerung – der Zeitpunkt der
    # Anwesenheit wird bewusst nicht erfasst (Anforderung V3-01)
    since: Mapped[datetime] = mapped_column(DateTime)
    # Zeitzone, deren Mitternacht den Eintrag löscht (leer = die der Installation)
    timezone: Mapped[str] = mapped_column(String(64), default="", server_default="")
    auto: Mapped[bool] = mapped_column(Boolean, default=False)

    user: Mapped["User"] = relationship(lazy="joined")


class PasswordReset(Base):
    """Token für die Passwort-vergessen-Funktion (nur Hash gespeichert)."""
    __tablename__ = "password_resets"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    used: Mapped[bool] = mapped_column(Boolean, default=False)

    user: Mapped["User"] = relationship(lazy="joined")


class BugReport(Base):
    """Fehlermeldung von Benutzern; Status durch Admins pflegbar."""
    __tablename__ = "bug_reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text, default="")
    steps: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(16), default="new")  # new | in_progress | resolved
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    user: Mapped["User | None"] = relationship(lazy="joined")
    images: Mapped[list["BugReportImage"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin"
    )
    comments: Mapped[list["BugReportComment"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin",
        order_by="BugReportComment.created_at",
    )


class BugReportComment(Base):
    """Kommentar der Administration zu einer Fehlermeldung (Verlauf)."""
    __tablename__ = "bug_report_comments"

    id: Mapped[int] = mapped_column(primary_key=True)
    report_id: Mapped[int] = mapped_column(ForeignKey("bug_reports.id", ondelete="CASCADE"))
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    text: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    user: Mapped["User | None"] = relationship(lazy="joined")


class BugReportImage(Base):
    __tablename__ = "bug_report_images"

    id: Mapped[int] = mapped_column(primary_key=True)
    report_id: Mapped[int] = mapped_column(ForeignKey("bug_reports.id", ondelete="CASCADE"))
    filename: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(64))
    path: Mapped[str] = mapped_column(String(512))  # Ablage unter DATA_DIR


class FeatureRequest(Base):
    """Featurewunsch mit Voting (eine Stimme je Benutzer, zurücknehmbar)."""
    __tablename__ = "feature_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text, default="")
    done: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    user: Mapped["User | None"] = relationship(lazy="joined")
    votes: Mapped[list["FeatureVote"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin"
    )


class FeatureVote(Base):
    __tablename__ = "feature_votes"
    __table_args__ = (UniqueConstraint("request_id", "user_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("feature_requests.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
