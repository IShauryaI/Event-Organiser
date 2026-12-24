"""Rules for joining and leaving an event.

The event row is locked while spots are counted, so two people cannot take the last spot.
"""

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from .models import Event, EventRegistration

CONFIRMED, WAITLIST, CANCELLED = 'confirmed', 'waitlist', 'cancelled'


class CannotRegister(Exception):
    """The message is safe to show to the user."""


@transaction.atomic
def register(user, event_id: int) -> EventRegistration:
    event = Event.objects.select_for_update().get(pk=event_id)
    if not event.is_active or event.date <= timezone.now():
        raise CannotRegister('This event is no longer open for registration.')
    registration = EventRegistration.objects.filter(volunteer=user, event=event).first()
    if registration and registration.status != CANCELLED:
        raise CannotRegister('You are already registered for this event.')
    status = CONFIRMED if event.spots_remaining() > 0 else WAITLIST
    if status == WAITLIST and not event.allow_waitlist:
        raise CannotRegister('This event is full.')
    registration = registration or EventRegistration(volunteer=user, event=event)
    registration.status, registration.registered_at = status, timezone.now()
    registration.save()
    return registration


@transaction.atomic
def cancel(registration: EventRegistration) -> list[EventRegistration]:
    """Leave the event. Anyone who gets the free spot is returned."""
    event = Event.objects.select_for_update().get(pk=registration.event_id)
    registration.status = CANCELLED
    registration.save(update_fields=['status'])
    return fill_free_spots(event)


def fill_free_spots(event: Event) -> list[EventRegistration]:
    """Move people from the waitlist into free spots, first come first served."""
    if event.date <= timezone.now():
        return []
    waiting = event.registrations.filter(status=WAITLIST).order_by('registered_at', 'id')
    moved = list(waiting.select_related('volunteer')[:event.spots_remaining()])
    EventRegistration.objects.filter(id__in=[person.id for person in moved]).update(status=CONFIRMED)
    for person in moved:
        person.status = CONFIRMED
    return moved


def email_volunteer(registration: EventRegistration) -> None:
    event, person = registration.event, registration.volunteer
    if registration.status == CONFIRMED:
        subject, status = f'Your spot at {event.title}', 'You have a spot. Please show this email at the event.'
    else:
        subject, status = f'You are on the waitlist for {event.title}', 'The event is full. We will email you if a spot opens.'
    send_mail(
        subject,
        f'Hello {person.first_name or person.username},\n\n{status}\n\n'
        f'Event: {event.title}\nWhen: {event.date:%B %d, %Y at %I:%M %p}\nWhere: {event.location}\n'
        f'Registration number: {registration.id}\n\nYou can cancel from your profile page.\n\nGreenEvents',
        settings.DEFAULT_FROM_EMAIL,
        [person.email],
        fail_silently=True,
    )


def email_organizer(registration: EventRegistration) -> None:
    event, person = registration.event, registration.volunteer
    send_mail(
        f'New registration for {event.title}',
        f'{person.get_full_name() or person.username} joined {event.title}.\nStatus: {registration.get_status_display()}\n'
        f'Spots taken: {event.total_registered()} of {event.capacity}\n\nGreenEvents',
        settings.DEFAULT_FROM_EMAIL,
        [event.organizer.email],
        fail_silently=True,
    )
