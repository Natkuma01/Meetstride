from django.urls import path

from .views import (
    CalendarDaysView,
    CategoryListView,
    EventDetailView,
    EventListCreateView,
    EventValidateView,
    ManageCancelView,
    ManageEventView,
    UpcomingEventsView,
)

urlpatterns = [
    path("events/", EventListCreateView.as_view(), name="event-list-create"),
    path("events/upcoming/", UpcomingEventsView.as_view(), name="event-upcoming"),
    path("events/validate/", EventValidateView.as_view(), name="event-validate"),
    path("events/days/", CalendarDaysView.as_view(), name="event-days"),
    path("events/<int:pk>/", EventDetailView.as_view(), name="event-detail"),
    path("categories/", CategoryListView.as_view(), name="category-list"),
    path("manage/", ManageEventView.as_view(), name="manage-event"),
    path("manage/cancel/", ManageCancelView.as_view(), name="manage-cancel"),
]
