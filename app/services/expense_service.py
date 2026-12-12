from typing import Any, Dict, List, Optional

from datetime import date

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.db.models import Expense
from app.db.schemas import ExpenseCreate


def _period_filters(year: Optional[int], month: Optional[int]) -> list:
    """Date-range filters (sargable, so ix_expenses_date is used) for a year or a year+month."""
    if year and month:
        end = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
        return [Expense.date >= date(year, month, 1), Expense.date < end]
    if year:
        return [Expense.date >= date(year, 1, 1), Expense.date < date(year + 1, 1, 1)]
    if month:
        return [func.extract('month', Expense.date) == month]
    return []


def _list_filters(
    start_date: Optional[date],
    end_date: Optional[date],
    category: Optional[str],
    expense_type: Optional[str],
    search: Optional[str],
) -> list:
    filters = []
    if start_date:
        filters.append(Expense.date >= start_date)
    if end_date:
        filters.append(Expense.date <= end_date)
    if category:
        filters.append(Expense.category == category)
    if expense_type:
        filters.append(Expense.type == expense_type)
    if search:
        search_like = f"%{search.strip()}%"
        filters.append(or_(Expense.description.ilike(search_like), Expense.category.ilike(search_like)))
    return filters


def _to_model(expense: ExpenseCreate) -> Expense:
    # Simplified Logic: No currency conversion.
    # amount_eur is always equal to amount, and exchange_rate is always 1.0
    expense.amount_eur = expense.amount
    expense.exchange_rate = 1.0

    return Expense(
        date=expense.date,
        type=expense.type,
        category=expense.category,
        description=expense.description,
        amount=expense.amount,
        currency=expense.currency,
        amount_eur=expense.amount_eur,
        exchange_rate=expense.exchange_rate,
        receipt_image_path=expense.receipt_image_path,
        is_verified=expense.is_verified
    )


class ExpenseService:
    @staticmethod
    def create_expense(db: Session, expense: ExpenseCreate) -> Expense:
        db_expense = _to_model(expense)
        db.add(db_expense)
        db.commit()
        db.refresh(db_expense)
        return db_expense

    @staticmethod
    def create_expenses(db: Session, expenses: List[ExpenseCreate]) -> None:
        """Insert many expenses in a single transaction."""
        db.add_all([_to_model(expense) for expense in expenses])
        db.commit()

    @staticmethod
    def update_expense(db: Session, expense_id: int, updates: Dict[str, Any]) -> Any:
        expense = db.query(Expense).filter(Expense.id == expense_id).first()
        if expense:
            for key, value in updates.items():
                if hasattr(expense, key):
                    setattr(expense, key, value)
            
            # Recalculate amount_eur if amount changed
            if 'amount' in updates:
                expense.amount_eur = expense.amount
                
            db.commit()
            db.refresh(expense)
            return expense
        return None

    @staticmethod
    def delete_expense(db: Session, expense_id: int) -> bool:
        expense = db.query(Expense).filter(Expense.id == expense_id).first()
        if expense:
            db.delete(expense)
            db.commit()
            return True
        return False

    @staticmethod
    def get_expenses(db: Session, skip: int = 0, limit: int = 100) -> List[Expense]:
        return db.query(Expense).order_by(Expense.date.desc()).offset(skip).limit(limit).all()

    @staticmethod
    def get_expenses_filtered(
        db: Session,
        skip: int = 0,
        limit: int = 100,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        category: Optional[str] = None,
        expense_type: Optional[str] = None,
        search: Optional[str] = None,
    ) -> List[Expense]:
        query = db.query(Expense).filter(*_list_filters(start_date, end_date, category, expense_type, search))
        return query.order_by(Expense.date.desc()).offset(skip).limit(limit).all()

    @staticmethod
    def count_expenses_filtered(
        db: Session,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        category: Optional[str] = None,
        expense_type: Optional[str] = None,
        search: Optional[str] = None,
    ) -> int:
        query = db.query(func.count(Expense.id)).filter(*_list_filters(start_date, end_date, category, expense_type, search))
        return int(query.scalar() or 0)

    @staticmethod
    def get_summary(db: Session, year: Optional[int] = None, month: Optional[int] = None) -> Dict[str, Any]:
        query = db.query(Expense).filter(*_period_filters(year, month))

        total_spent = query.filter(Expense.type == 'expense').with_entities(func.sum(Expense.amount_eur)).scalar() or 0
        total_income = query.filter(Expense.type == 'income').with_entities(func.sum(Expense.amount_eur)).scalar() or 0

        return {
            "total_spent": total_spent,
            "total_income": total_income,
            "balance": total_income - total_spent,
        }

    @staticmethod
    def get_category_breakdown(
        db: Session, year: Optional[int] = None, month: Optional[int] = None, expense_type: str = 'expense'
    ) -> Dict[str, float]:
        query = db.query(Expense).filter(*_period_filters(year, month))

        category_stats = query.filter(Expense.type == expense_type).with_entities(
            Expense.category, func.sum(Expense.amount_eur)
        ).group_by(Expense.category).all()

        return {cat: float(amt) for cat, amt in category_stats}

    @staticmethod
    def get_top_descriptions(db: Session, year: int, month: Optional[int] = None, limit: int = 5) -> list[tuple[str, float, int]]:
        """(description or category, total, count) of the biggest expense sources in the period."""
        label = func.coalesce(func.nullif(Expense.description, ''), Expense.category)
        total = func.sum(Expense.amount_eur)
        rows = db.query(label, total, func.count(Expense.id)).filter(
            *_period_filters(year, month), Expense.type == 'expense'
        ).group_by(label).order_by(total.desc()).limit(limit).all()
        return [(name, float(amount), int(count)) for name, amount, count in rows]

    @staticmethod
    def get_weekday_totals(db: Session, year: int, month: Optional[int] = None) -> list[float]:
        """Expense totals per weekday, Monday first."""
        dow = func.extract('dow', Expense.date)  # 0 = Sunday on SQLite and Postgres
        rows = db.query(dow, func.sum(Expense.amount_eur)).filter(
            *_period_filters(year, month), Expense.type == 'expense'
        ).group_by(dow).all()
        totals = [0.0] * 7
        for day, amount in rows:
            totals[(int(day) + 6) % 7] += float(amount)
        return totals

    @staticmethod
    def get_monthly_breakdown(db: Session, year: int) -> list[dict]:
        """Returns income, spent, balance for each month of the given year (1-12)."""
        query = db.query(Expense).filter(*_period_filters(year, None))

        monthly = query.with_entities(
            func.extract('month', Expense.date).label('month'),
            Expense.type,
            func.sum(Expense.amount_eur).label('total'),
        ).group_by(
            func.extract('month', Expense.date),
            Expense.type,
        ).all()

        result = []
        for m in range(1, 13):
            result.append({"month": m, "income": 0.0, "spent": 0.0, "balance": 0.0})

        for month_num, etype, total in monthly:
            idx = int(month_num) - 1
            if 0 <= idx < 12:
                if etype == 'income':
                    result[idx]["income"] = float(total)
                elif etype == 'expense':
                    result[idx]["spent"] = float(total)

        for entry in result:
            entry["balance"] = entry["income"] - entry["spent"]

        return result

    @staticmethod
    def get_daily_breakdown(db: Session, year: int, month: int) -> list[dict]:
        """Returns income, spent, balance for each day of the given month."""
        import calendar
        days_in_month = calendar.monthrange(year, month)[1]

        query = db.query(Expense).filter(*_period_filters(year, month))

        daily = query.with_entities(
            func.extract('day', Expense.date).label('day'),
            Expense.type,
            func.sum(Expense.amount_eur).label('total'),
        ).group_by(
            func.extract('day', Expense.date),
            Expense.type,
        ).all()

        result = []
        for d in range(1, days_in_month + 1):
            result.append({"day": d, "income": 0.0, "spent": 0.0, "balance": 0.0})

        for day_num, etype, total in daily:
            idx = int(day_num) - 1
            if 0 <= idx < days_in_month:
                if etype == 'income':
                    result[idx]["income"] = float(total)
                elif etype == 'expense':
                    result[idx]["spent"] = float(total)

        for entry in result:
            entry["balance"] = entry["income"] - entry["spent"]

        return result
