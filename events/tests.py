from datetime import timedelta

from django.contrib.auth.models import User
from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import Event, EventRegistration, OrganizerProfile, VolunteerProfile

PASSWORD = 'a-long-passphrase'


class Setup(TestCase):
    def setUp(self):
        self.organizer = self.person('olive', organizer=True)
        self.ann, self.bob, self.cat = (self.person(name) for name in ('ann', 'bob', 'cat'))
        self.event = self.make_event()

    def person(self, name, organizer=False):
        user = User.objects.create_user(name, f'{name}@example.com', PASSWORD, first_name=name.title())
        if organizer:
            OrganizerProfile.objects.create(user=user, organization_name='Trees')
        else:
            VolunteerProfile.objects.create(user=user)
        return user

    def make_event(self, days=5, **changes):
        values = {'title': 'Beach day', 'description': 'Pick up litter', 'category': 'beach_cleanup', 'location': 'Windsor', 'capacity': 1}
        return Event.objects.create(organizer=self.organizer, date=timezone.now() + timedelta(days=days), **{**values, **changes})

    def visit(self, user, name, event=None, method='get', **data):
        self.client.force_login(user, backend='django.contrib.auth.backends.ModelBackend')
        return getattr(self.client, method)(reverse(name, args=[(event or self.event).id]), data)

    def join(self, user, event=None):
        return self.visit(user, 'register_event', event, 'post')

    def leave(self, user, event=None):
        return self.visit(user, 'cancel_registration', event, 'post')

    def status(self, user, event=None):
        found = EventRegistration.objects.filter(volunteer=user, event=event or self.event).first()
        return found and found.status


class RegistrationTests(Setup):
    def test_first_person_gets_the_spot_and_the_next_waits(self):
        self.join(self.ann)
        self.join(self.bob)
        self.assertEqual((self.status(self.ann), self.status(self.bob)), ('confirmed', 'waitlist'))
        self.assertEqual(self.event.spots_remaining(), 0)

    def test_a_free_spot_goes_to_the_first_person_waiting(self):
        for person in (self.ann, self.bob, self.cat):
            self.join(person)
        mail.outbox.clear()
        self.leave(self.ann)
        self.assertEqual([self.status(p) for p in (self.ann, self.bob, self.cat)], ['cancelled', 'confirmed', 'waitlist'])
        self.assertEqual([(m.to, m.subject) for m in mail.outbox], [(['bob@example.com'], 'Your spot at Beach day')])

    def test_leaving_the_waitlist_moves_nobody(self):
        for person in (self.ann, self.bob, self.cat):
            self.join(person)
        self.leave(self.bob)
        self.assertEqual([self.status(p) for p in (self.ann, self.bob, self.cat)], ['confirmed', 'cancelled', 'waitlist'])

    def test_joining_again_goes_to_the_back_of_the_line(self):
        for person in (self.ann, self.bob):
            self.join(person)
        self.leave(self.ann)
        self.join(self.ann)
        self.assertEqual((self.status(self.ann), self.status(self.bob)), ('waitlist', 'confirmed'))
        self.assertEqual(EventRegistration.objects.count(), 2)

    def test_joining_twice_changes_nothing(self):
        self.join(self.ann)
        self.join(self.ann)
        self.assertEqual(EventRegistration.objects.count(), 1)

    def test_full_event_without_a_waitlist(self):
        event = self.make_event(allow_waitlist=False)
        self.join(self.ann, event)
        self.join(self.bob, event)
        self.assertIsNone(self.status(self.bob, event))

    def test_past_and_closed_events_are_refused(self):
        for event in (self.make_event(days=-1), self.make_event(is_active=False)):
            self.join(self.ann, event)
            self.assertIsNone(self.status(self.ann, event))

    def test_emails_tell_the_truth(self):
        self.join(self.ann)
        self.assertEqual([m.to for m in mail.outbox], [['ann@example.com'], ['olive@example.com']])
        self.join(self.bob)
        self.assertIn('waitlist', mail.outbox[2].subject)

    def test_opening_a_link_does_not_register_or_cancel(self):
        self.assertEqual(self.visit(self.ann, 'register_event').status_code, 405)
        self.join(self.ann)
        self.assertEqual(self.visit(self.ann, 'cancel_registration').status_code, 405)
        self.assertEqual(self.status(self.ann), 'confirmed')

    def test_organizers_cannot_register(self):
        self.join(self.organizer)
        self.assertIsNone(self.status(self.organizer))

    def test_more_spots_let_people_in(self):
        self.join(self.ann)
        self.join(self.bob)
        date = self.event.date.strftime('%Y-%m-%dT%H:%M')
        answer = self.visit(
            self.organizer, 'edit_event', method='post', title='Beach day', description='x', category='beach_cleanup',
            location='Windsor', date=date, end_date=date, capacity=2, allow_waitlist='on',
        )
        self.assertEqual(answer.status_code, 302)
        self.assertEqual(self.status(self.bob), 'confirmed')


class OrganizerTests(Setup):
    def test_only_the_owner_can_edit_delete_or_see_people(self):
        other = self.person('oscar', organizer=True)
        for name in ('edit_event', 'delete_event', 'view_registrations'):
            self.assertEqual(self.visit(other, name, method='post').status_code, 302)
            self.assertEqual(self.visit(self.organizer, name).status_code, 200)
        self.assertTrue(Event.objects.filter(pk=self.event.pk).exists())

    def test_volunteers_cannot_create_events(self):
        self.client.force_login(self.ann, backend='django.contrib.auth.backends.ModelBackend')
        self.assertRedirects(self.client.get(reverse('create_event')), reverse('home'))

    def test_owner_can_delete(self):
        self.visit(self.organizer, 'delete_event', method='post')
        self.assertFalse(Event.objects.exists())


class PageTests(Setup):
    def test_search(self):
        self.make_event(title='Plant trees', category='tree_planting')
        found = self.client.get(reverse('home'), {'query': 'plant'})
        self.assertEqual([e.title for e in found.context['events']], ['Plant trees'])
        found = self.client.get(reverse('home'), {'category': 'beach_cleanup'})
        self.assertEqual([e.title for e in found.context['events']], ['Beach day'])

    def test_public_pages_open(self):
        for name in ('home', 'about', 'contact', 'signup_choice', 'volunteer_signup', 'organizer_signup'):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)
        self.assertEqual(self.client.get(reverse('event_detail', args=[self.event.id])).status_code, 200)

    def test_private_pages_need_a_login(self):
        for name in ('my_profile', 'create_event', 'edit_volunteer_profile', 'edit_organizer_profile'):
            self.assertEqual(self.client.get(reverse(name)).status_code, 302, name)

    def test_both_dashboards(self):
        past = self.make_event(days=-2)
        EventRegistration.objects.create(volunteer=self.ann, event=past)
        self.client.force_login(self.ann, backend='django.contrib.auth.backends.ModelBackend')
        page = self.client.get(reverse('my_profile'))
        self.assertEqual((page.context['past_events'], page.context['total_points']), (1, 10))
        self.client.force_login(self.organizer, backend='django.contrib.auth.backends.ModelBackend')
        self.assertEqual(self.client.get(reverse('my_profile')).context['total_events'], 2)

    def test_login_and_password_reset(self):
        self.assertEqual(self.client.get(reverse('login'), follow=True).status_code, 200)
        self.client.post(reverse('password_reset'), {'email': 'ann@example.com'})
        link = next(word for word in mail.outbox[0].body.split() if 'password-reset' in word)
        page = self.client.get(link, follow=True)
        self.assertEqual(page.status_code, 200)
        self.client.post(page.redirect_chain[-1][0], {'new_password1': 'another-long-phrase', 'new_password2': 'another-long-phrase'})
        self.assertTrue(self.client.login(username='ann', password='another-long-phrase'))

    def test_signup(self):
        self.client.post(reverse('volunteer_signup'), {
            'username': 'dan', 'first_name': 'Dan', 'last_name': 'D', 'email': 'dan@example.com', 'password1': PASSWORD, 'password2': PASSWORD,
        })
        self.assertTrue(User.objects.get(username='dan').volunteer_profile)

    @override_settings(CONTACT_EMAIL='team@example.com')
    def test_contact_form(self):
        self.client.post(reverse('contact'), {'name': 'A', 'email': 'a@example.com', 'subject': 'Hi', 'message': 'Hello'})
        self.assertEqual(mail.outbox[0].to, ['team@example.com'])


class GoogleTests(TestCase):
    def test_button_shows_only_when_set_up(self):
        self.assertNotContains(self.client.get(reverse('account_login')), 'Continue with Google')
        apps = {'google': {'APPS': [{'client_id': 'x', 'secret': 'y'}]}}
        with override_settings(SOCIALACCOUNT_PROVIDERS=apps):
            self.assertContains(self.client.get(reverse('account_login')), 'Continue with Google')


class SampleDataTests(TestCase):
    def test_sample_data_loads(self):
        call_command('loaddata', *(f'fixtures/{n}.json' for n in ('users', 'organizer_profiles', 'volunteer_profiles', 'events', 'registrations')), verbosity=0)
        self.assertGreater(EventRegistration.objects.count(), 250)
        self.assertFalse(User.objects.filter(is_superuser=True).exists())
