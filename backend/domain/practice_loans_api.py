from fastapi import APIRouter, Depends

from core.audit import record
from core.auth import actor, allow
from core.db import transaction
from core.records import scan
from domain import practice_loans_service as service
from domain.practice_loans_model import practice_loans
from domain.practice_loans_schemas import AllocatePracticeLoan, ReturnPracticeFlag

router = APIRouter()


@router.get('/practice_loans')
def list_practice_loans(user=Depends(actor)):
    with transaction() as conn:
        loans = scan(conn, practice_loans)
        output = []
        for loan in loans:
            output.append(service.load_loan(conn, loan['code']))
        return output


@router.post('/practice_loans/allocate')
def allocate_practice_loan(data: AllocatePracticeLoan, user=Depends(actor)):
    allow(user, ('operator', 'reviewer'))
    with transaction() as conn:
        output = service.allocate_practice_loan(conn, user, data)
        record(conn, user, 'practice_loans.allocate')
        return output


@router.post('/practice_loans/return-flag')
def return_practice_flag(data: ReturnPracticeFlag, user=Depends(actor)):
    allow(user, ('reviewer',))
    with transaction() as conn:
        output = service.return_practice_flag(conn, user, data)
        record(conn, user, 'practice_loans.return_flag')
        return output
