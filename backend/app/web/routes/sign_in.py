"""The sign-in screen, and the account of who's signed in."""

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel

from app.setup import accounts
from app.web.needs import COOKIE, Act

open_to_all = APIRouter()
router = APIRouter()


class EmailAndPassword(BaseModel):
    email: str = ""
    password: str = ""


class NewPassword(BaseModel):
    old: str = ""
    password: str = ""


class SignInShape(BaseModel):
    email: str | None  # who's signed in
    can_add: bool = False  # an account can be created on this screen
    is_new: bool = False  # and no one has one yet


def _keep(request: Request, response: Response, secret: str) -> None:
    response.set_cookie(
        COOKIE,
        secret,
        max_age=int(accounts.STAYS.total_seconds()),
        httponly=True,
        samesite="strict",
        secure=request.url.scheme == "https",
    )


@open_to_all.get("")
def show(request: Request, act: Act) -> SignInShape:
    with act() as session:
        try:
            account = accounts.signed_in(session, request.cookies.get(COOKIE))
            return SignInShape(email=account.email)
        except accounts.NotSignedIn:
            can_add = request.app.state.adds_accounts
            is_new = can_add and not accounts.has_account(session)
            return SignInShape(email=None, can_add=can_add, is_new=is_new)


@open_to_all.post("")
def sign_in(request: Request, response: Response, act: Act, typed: EmailAndPassword) -> SignInShape:
    place = request.client.host if request.client else ""
    account_id = accounts.check_sign_in(
        request.app.state.engine, typed.email, typed.password, place
    )
    with act() as session:
        _keep(request, response, accounts.start(session, account_id))
    return SignInShape(email=typed.email.strip().lower())


@open_to_all.post("/new", status_code=201)
def create(request: Request, response: Response, act: Act, typed: EmailAndPassword) -> SignInShape:
    """Only on one's own computer."""
    with act() as session:
        if not request.app.state.adds_accounts:
            raise accounts.NotSignedIn
        account = accounts.add_account(session, typed.email, typed.password)
        _keep(request, response, accounts.start(session, account.id))
        return SignInShape(email=account.email)


@open_to_all.delete("", status_code=204)
def sign_out(request: Request, response: Response, act: Act) -> None:
    with act() as session:
        accounts.end(session, request.cookies.get(COOKIE))
    response.delete_cookie(COOKIE, httponly=True, samesite="strict")


@router.put("/password", status_code=204)
def change(request: Request, response: Response, act: Act, typed: NewPassword) -> None:
    with act() as session:
        account = accounts.signed_in(session, request.cookies.get(COOKIE))
        accounts.change_password(session, account, typed.old, typed.password)
        _keep(request, response, accounts.start(session, account.id))
