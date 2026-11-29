from datetime import date, datetime, time, timedelta

from sqlalchemy import and_, exists, select
from sqlalchemy.orm import Session

from app.infrastructure.models.news_analysis import NewsAnalysis
from app.infrastructure.models.news_article import NewsArticle
from app.infrastructure.models.news_keywords import NewsKeyword
from app.infrastructure.models.news_mention import NewsMention

class NewsRepository:
    @staticmethod
    def get_news_by_date(
        db: Session,
        company_id: int,
        target_date: date,
        page: int,
        size: int,
    ):
        start_datetime = datetime.combine(target_date, time.min)
        end_datetime = start_datetime + timedelta(days=1)

        result = db.execute(
            select(
                NewsArticle.id,
                NewsArticle.title,
                NewsArticle.link,
                NewsArticle.pub_date,
                NewsAnalysis.summary,
                NewsAnalysis.sentiment,
                NewsAnalysis.sentiment_score,
            )
            .outerjoin(
                NewsAnalysis,
                and_(
                    NewsAnalysis.article_id == NewsArticle.id,
                    NewsAnalysis.company_id == company_id,
                ),
            )
            .where(
                NewsArticle.pub_date >= start_datetime,
                NewsArticle.pub_date < end_datetime,
                exists().where(
                    and_(
                        NewsMention.article_id == NewsArticle.id,
                        NewsMention.company_id == company_id,
                    )
                ),
            )
            .order_by(NewsArticle.pub_date.desc())
            .offset((page - 1) * size)
            .limit(size + 1)
        )

        return result.all()

    @staticmethod
    def get_news_for_daily_analysis(
        db: Session,
        company_id: int,
        target_date: date,
    ):
        start_datetime = datetime.combine(target_date, time.min)
        end_datetime = start_datetime + timedelta(days=1)

        result = db.execute(
            select(
                NewsArticle.id,
                NewsArticle.title,
                NewsArticle.pub_date,
                NewsAnalysis.summary,
                NewsAnalysis.sentiment,
                NewsAnalysis.sentiment_score,
            )
            .outerjoin(
                NewsAnalysis,
                and_(
                    NewsAnalysis.article_id == NewsArticle.id,
                    NewsAnalysis.company_id == company_id,
                ),
            )
            .where(
                NewsArticle.pub_date >= start_datetime,
                NewsArticle.pub_date < end_datetime,
                exists().where(
                    and_(
                        NewsMention.article_id == NewsArticle.id,
                        NewsMention.company_id == company_id,
                    )
                ),
            )
            .order_by(NewsArticle.pub_date.asc())
        )

        return result.all()

    @staticmethod
    def get_keywords_by_article_ids(
        db: Session,
        article_ids: list[int],
    ):
        if not article_ids:
            return []

        result = db.execute(
            select(
                NewsKeyword.article_id,
                NewsKeyword.keyword,
            )
            .where(NewsKeyword.article_id.in_(article_ids))
            .order_by(NewsKeyword.article_id, NewsKeyword.id)
        )

        return result.all()