import logging
import os
import time
import importlib
from datetime import datetime
from abc import abstractmethod, ABC
from typing import Optional

from email.utils import formataddr
from django.conf import settings
from django.contrib.sites.models import Site
from django.core.exceptions import ValidationError
from django.core.mail import EmailMultiAlternatives
from django.db import models
from django.template.loader import select_template
from django.utils.functional import cached_property
from django.utils.translation import gettext_lazy as _
from django.utils.translation import gettext
from django.utils import timezone
from django.utils.timezone import now
from django.urls import reverse

from .fields import DynamicImageField
from .settings import newsletter_settings, SUPPORTED_THUMBNAILERS
from .utils import (
    make_activation_code, get_default_sites, ACTIONS
)

logger = logging.getLogger(__name__)

AUTH_USER_MODEL = getattr(settings, 'AUTH_USER_MODEL', 'auth.User')


class Newsletter(models.Model):
    site = models.ManyToManyField(Site, default=get_default_sites)

    title = models.CharField(
        max_length=200, verbose_name=_('newsletter title')
    )
    slug = models.SlugField(db_index=True, unique=True)

    email = models.EmailField(
        verbose_name=_('e-mail'), help_text=_('Sender e-mail')
    )
    sender = models.CharField(
        max_length=200, verbose_name=_('sender'), help_text=_('Sender name')
    )

    subscription_generator_class = models.CharField(
        max_length=200, blank=True, null=True,
        verbose_name=_('subscription generator class'),
        help_text=_('Class for generating subscriptions dynamically')
    )

    visible = models.BooleanField(
        default=True, verbose_name=_('visible'), db_index=True
    )

    send_html = models.BooleanField(
        default=True, verbose_name=_('send html'),
        help_text=_('Whether or not to send HTML versions of e-mails.')
    )

    enable_unsubscribe = models.BooleanField(
        default=True, verbose_name=_('enable unsubscribe'),
        help_text = _('Enable unsubscribe links in e-mails.')
    )

    objects = models.Manager()

    def get_templates(self, action):
        """
        Return a subject, text, HTML tuple with e-mail templates for
        a particular action. Returns a tuple with subject, text and e-mail
        template.
        """

        assert action in ACTIONS + ('message', ), 'Unknown action: %s' % action

        # Common substitutions for filenames
        tpl_subst = {
            'action': action,
            'newsletter': self.slug
        }

        # Common root path for all the templates
        tpl_root = 'newsletter/message/'

        subject_template = select_template([
            tpl_root + '%(newsletter)s/%(action)s_subject.txt' % tpl_subst,
            tpl_root + '%(action)s_subject.txt' % tpl_subst,
        ])

        text_template = select_template([
            tpl_root + '%(newsletter)s/%(action)s.txt' % tpl_subst,
            tpl_root + '%(action)s.txt' % tpl_subst,
        ])

        if self.send_html:
            html_template = select_template([
                tpl_root + '%(newsletter)s/%(action)s.html' % tpl_subst,
                tpl_root + '%(action)s.html' % tpl_subst,
            ])
        else:
            # HTML templates are not required
            html_template = None

        return subject_template, text_template, html_template

    def get_subscription_generator(self):
        if self.subscription_generator_class:
            if "." not in self.subscription_generator_class:
                raise ModuleNotFoundError("missing module for subscription generator class")
            module_name, class_name = self.subscription_generator_class.rsplit(".", 1)
            module = importlib.import_module(module_name)
            generator_class = getattr(module, class_name)
            if not (isinstance(generator_class, type) and issubclass(generator_class, SubscriptionGenerator)):
                raise TypeError(f"{self.subscription_generator_class} is not a SubscriptionGenerator")
            if generator_class.__abstractmethods__:
                raise TypeError(
                    f"{self.subscription_generator_class} must implement "
                    f"{', '.join(sorted(generator_class.__abstractmethods__))}"
                )
            self.subscription_generator = generator_class()
            return self.subscription_generator
        else:
            return None

    def find_generator_entry(self, email):
        """
        Returns the generator's (name, email) entry for `email` (case-insensitive), or None
        """
        generator = self.get_subscription_generator()
        if not generator:
            return None
        return generator.find_subscription(self, email)

    def create_subscription_from_generator(self, email, user=None, commit=True):
        """
        Creates a Subscription if `email` is among the generator's recipients,
        else returns None. Pass commit=False when validating a request or
        preparing a direct opt-out.
        """
        match = self.find_generator_entry(email)
        if not match:
            return None
        if user:
            subscription = Subscription(newsletter=self, user=user, subscribed=True)
        else:
            subscription = Subscription(newsletter=self, email=email, name=match[0], subscribed=True)
        if commit:
            subscription.save()
        return subscription

    def __str__(self):
        return self.title

    class Meta:
        verbose_name = _('newsletter')
        verbose_name_plural = _('newsletters')

    def get_absolute_url(self):
        return reverse('newsletter_detail', kwargs={'newsletter_slug': self.slug})

    def subscribe_url(self):
        return reverse('newsletter_subscribe_request', kwargs={'newsletter_slug': self.slug})

    def unsubscribe_url(self):
        return reverse('newsletter_unsubscribe_request', kwargs={'newsletter_slug': self.slug})

    def update_url(self):
        return reverse('newsletter_update_request', kwargs={'newsletter_slug': self.slug})

    def archive_url(self):
        return reverse('newsletter_archive', kwargs={'newsletter_slug': self.slug})

    def get_sender(self):
        return get_address(self.sender, self.email)

    def get_subscriptions(self):
        logger.debug('Looking up subscribers for %s', self)

        return Subscription.objects.filter(newsletter=self, subscribed=True)

    @classmethod
    def get_default(cls):
        try:
            return cls.objects.all()[0].pk
        except IndexError:
            return None


def newsletter_presave(sender, instance, **kwargs):
    if instance.subscription_generator_class:
        instance.get_subscription_generator()


models.signals.pre_save.connect(newsletter_presave, Newsletter)


class Subscription(models.Model):
    # Instances used for display or generated recipients need not be saved.
    # Persist them only to retain an activation code between requests or to
    # record an explicit subscription decision, including an opt-out.
    user = models.ForeignKey(
        AUTH_USER_MODEL, blank=True, null=True, verbose_name=_('user'),
        on_delete=models.CASCADE
    )

    name_field = models.CharField(
        db_column='name', max_length=200, blank=True, null=True,
        verbose_name=_('name'), help_text=_('optional')
    )

    def get_name(self):
        if self.user:
            return self.user.get_full_name()
        return self.name_field

    def set_name(self, name):
        if not self.user:
            self.name_field = name
    name = property(get_name, set_name)

    email_field = models.EmailField(
        db_column='email', verbose_name=_('e-mail'), db_index=True,
        blank=True, null=True
    )

    def get_email(self):
        if self.user:
            return self.user.email
        return self.email_field

    def set_email(self, email):
        if not self.user:
            self.email_field = email
    email = property(get_email, set_email)

    def update(self, action):
        """
        Update subscription according to requested action:
        subscribe/unsubscribe/update/, then save the changes.
        """

        assert action in ('subscribe', 'update', 'unsubscribe')

        # If a new subscription or update, make sure it is subscribed
        # Else, unsubscribe
        if action == 'subscribe' or action == 'update':
            self.subscribed = True
        else:
            self.subscribed = False
            self.unsubscribed = True

        logger.debug(
            _('Updated subscription %(subscription)s to %(action)s.'),
            {
                'subscription': self,
                'action': action
            }
        )

        # This triggers the subscribe() and/or unsubscribe() methods, taking
        # care of stuff like maintaining the (un)subscribe date.
        self.save()

    def _subscribe(self):
        """
        Internal helper method for managing subscription state
        during subscription.
        """
        logger.debug('Subscribing subscription %s.', self)

        self.subscribe_date = now()
        self.subscribed = True
        self.unsubscribed = False

    def _unsubscribe(self):
        """
        Internal helper method for managing subscription state
        during unsubscription.
        """
        logger.debug('Unsubscribing subscription %s.', self)

        self.subscribed = False
        self.unsubscribed = True
        self.unsubscribe_date = now()

    def save(self, *args, **kwargs):
        """
        Perform some basic validation and state maintenance of Subscription.
        TODO: Move this code to a more suitable place (i.e. `clean()`) and
        cleanup the code. Refer to comment below and
        https://docs.djangoproject.com/en/dev/ref/models/instances/#django.db.models.Model.clean
        """
        assert self.user or self.email_field, \
            _('Neither an email nor a username is set. This asks for '
              'inconsistency!')
        assert ((self.user and not self.email_field) or
                (self.email_field and not self.user)), \
            _('If user is set, email must be null and vice versa.')

        # This is a lame way to find out if we have changed but using Django
        # API internals is bad practice. This is necessary to discriminate
        # from a state where we have never been subscribed but is mostly for
        # backward compatibility. It might be very useful to make this just
        # one attribute 'subscribe' later. In this case unsubscribed can be
        # replaced by a method property.

        if self.pk:
            assert(Subscription.objects.filter(pk=self.pk).count() == 1)

            subscription = Subscription.objects.get(pk=self.pk)
            old_subscribed = subscription.subscribed
            old_unsubscribed = subscription.unsubscribed

            # If we are subscribed now and we used not to be so, subscribe.
            # If we user to be unsubscribed but are not so anymore, subscribe.
            if ((self.subscribed and not old_subscribed) or
               (old_unsubscribed and not self.unsubscribed)):
                self._subscribe()

                assert not self.unsubscribed
                assert self.subscribed

            # If we are unsubcribed now and we used not to be so, unsubscribe.
            # If we used to be subscribed but are not subscribed anymore,
            # unsubscribe.
            elif ((self.unsubscribed and not old_unsubscribed) or
                  (old_subscribed and not self.subscribed)):
                self._unsubscribe()

                assert not self.subscribed
                assert self.unsubscribed
        else:
            if self.subscribed:
                self._subscribe()
            elif self.unsubscribed:
                self._unsubscribe()

        super().save(*args, **kwargs)

    ip = models.GenericIPAddressField(_("IP address"), blank=True, null=True)

    newsletter = models.ForeignKey(
        Newsletter, verbose_name=_('newsletter'), on_delete=models.CASCADE
    )

    create_date = models.DateTimeField(editable=False, default=now)

    activation_code = models.CharField(
        verbose_name=_('activation code'), max_length=40,
        default=make_activation_code
    )

    subscribed = models.BooleanField(
        default=False, verbose_name=_('subscribed'), db_index=True
    )
    subscribe_date = models.DateTimeField(
        verbose_name=_("subscribe date"), null=True, blank=True
    )

    # This should be a pseudo-field, I reckon.
    unsubscribed = models.BooleanField(
        default=False, verbose_name=_('unsubscribed'), db_index=True
    )
    unsubscribe_date = models.DateTimeField(
        verbose_name=_("unsubscribe date"), null=True, blank=True
    )

    def __str__(self):
        if self.name:
            return _("%(name)s <%(email)s> to %(newsletter)s") % {
                'name': self.name,
                'email': self.email,
                'newsletter': self.newsletter
            }

        else:
            return _("%(email)s to %(newsletter)s") % {
                'email': self.email,
                'newsletter': self.newsletter
            }

    class Meta:
        verbose_name = _('subscription')
        verbose_name_plural = _('subscriptions')
        unique_together = ('user', 'email_field', 'newsletter')

    def get_recipient(self):
        return get_address(self.name, self.email)

    def send_activation_email(self, action, site=None):
        assert action in ACTIONS, 'Unknown action: %s' % action

        subject_template, text_template, html_template = self.newsletter.get_templates(action)

        context = get_render_context(
            date=self.subscribe_date,
            site=site or Site.objects.get_current(),
            newsletter=self.newsletter,
            subscription=self,
        )

        subject = subject_template.render(context).strip()
        text = text_template.render(context)
        html = html_template.render(context) if html_template else None

        message = EmailMultiAlternatives(
            subject, text,
            from_email=self.newsletter.get_sender(),
            to=[self.email]
        )
        if html:
            message.attach_alternative(html, "text/html")

        message.send()

        logger.debug(
            'Activation email sent for action "%(action)s" to %(subscriber)s '
            'with activation code "%(action_code)s".', {
                'action_code': self.activation_code,
                'action': action,
                'subscriber': self
            }
        )

    def subscribe_activate_url(self):
        return reverse('newsletter_update_activate', kwargs={
            'newsletter_slug': self.newsletter.slug,
            'email': self.email,
            'action': 'subscribe',
            'activation_code': self.activation_code
        })

    def unsubscribe_activate_url(self):
        return reverse('newsletter_update_activate', kwargs={
            'newsletter_slug': self.newsletter.slug,
            'email': self.email,
            'action': 'unsubscribe',
            'activation_code': self.activation_code
        })

    def update_activate_url(self):
        return reverse('newsletter_update_activate', kwargs={
            'newsletter_slug': self.newsletter.slug,
            'email': self.email,
            'action': 'update',
            'activation_code': self.activation_code
        })


class Article(models.Model):
    """
    An Article within a Message which will be sent through a Submission.
    """

    sortorder = models.PositiveIntegerField(
        help_text=_('Sort order determines the order in which articles are '
                    'concatenated in a post.'),
        verbose_name=_('sort order'), blank=True
    )

    title = models.CharField(max_length=200, verbose_name=_('title'))
    text = models.TextField(verbose_name=_('text'))

    url = models.URLField(
        verbose_name=_('link'), blank=True, null=True
    )

    # Make this a foreign key for added elegance
    image = DynamicImageField(
        upload_to='newsletter/images/%Y/%m/%d', blank=True, null=True,
        verbose_name=_('image')
    )
    image_thumbnail_width = models.IntegerField(null=True, blank=True, verbose_name=_('image thumbnail width'))
    image_use_original = models.BooleanField(default=False, verbose_name=_('use original image'))
    image_below_text = models.BooleanField(default=False)

    # Message this article is associated with
    # TODO: Refactor post to message (post is legacy notation).
    post = models.ForeignKey(
        'Message', verbose_name=_('message'), related_name='articles',
        on_delete=models.CASCADE
    )

    class Meta:
        ordering = ('sortorder',)
        verbose_name = _('article')
        verbose_name_plural = _('articles')
        unique_together = ('post', 'sortorder')

    def __str__(self):
        return self.title

    def thumbnail_template(self):
        if self.image_use_original:
            return SUPPORTED_THUMBNAILERS['no-thumbnail']
        return newsletter_settings.THUMBNAIL_TEMPLATE

    def _image_thumbnail_dimensions(self):
        if self.image and self.image.width > 0:
            w = self.image_thumbnail_width or 200
            h = self.image.height * w // self.image.width
        else:
            w, h = 200, 200
        return w, h

    def image_thumbnail_size(self):
        w, h = self._image_thumbnail_dimensions()
        return f'{w}x{h}'

    def image_thumbnail_size_width(self):
        return self._image_thumbnail_dimensions()[0]

    def image_thumbnail_size_height(self):
        return self._image_thumbnail_dimensions()[1]

    def save(self, **kwargs):
        if self.sortorder is None:
            # If saving a new object get the next available Article ordering
            # as to assure uniqueness.
            self.sortorder = self.post.get_next_article_sortorder()

        super().save()


def attachment_upload_to(instance, filename):
    return os.path.join(
        'newsletter', 'attachments',
        datetime.utcnow().strftime('%Y-%m-%d'),
        str(instance.message.id),
        filename
    )


class Attachment(models.Model):
    """ Attachment for a Message. """
    class Meta:
        verbose_name = _('attachment')
        verbose_name_plural = _('attachments')

    def __str__(self):
        return _("%(file_name)s on %(message)s") % {
            'file_name': self.file_name,
            'message': self.message
        }

    file = models.FileField(
        upload_to=attachment_upload_to,
        blank=False, null=False,
        verbose_name=_('attachment')
    )

    message = models.ForeignKey(
        'Message', verbose_name=_('message'), on_delete=models.CASCADE, related_name='attachments',
    )

    @property
    def file_name(self):
        return os.path.split(self.file.name)[1]


def get_default_newsletter():
    return Newsletter.get_default()


class Message(models.Model):
    """ Message as sent through a Submission. """

    title = models.CharField(max_length=200, verbose_name=_('title'))
    slug = models.SlugField(verbose_name=_('slug'))

    newsletter = models.ForeignKey(
        Newsletter, verbose_name=_('newsletter'), on_delete=models.CASCADE, default=get_default_newsletter
    )

    date_create = models.DateTimeField(
        verbose_name=_('created'), auto_now_add=True, editable=False
    )
    date_modify = models.DateTimeField(
        verbose_name=_('modified'), auto_now=True, editable=False
    )

    class Meta:
        verbose_name = _('message')
        verbose_name_plural = _('messages')
        unique_together = ('slug', 'newsletter')

    def __str__(self):
        try:
            return _("%(title)s in %(newsletter)s") % {
                'title': self.title,
                'newsletter': self.newsletter
            }
        except Newsletter.DoesNotExist:
            logger.warning('No newsletter has been set for this message yet.')
            return self.title

    def get_next_article_sortorder(self):
        """ Get next available sortorder for Article. """

        next_order = self.articles.aggregate(
            models.Max('sortorder')
        )['sortorder__max']

        if next_order:
            return next_order + 10
        else:
            return 10

    @cached_property
    def _templates(self):
        """Return a (subject_template, text_template, html_template) tuple."""
        return self.newsletter.get_templates('message')

    @property
    def subject_template(self):
        return self._templates[0]

    @property
    def text_template(self):
        return self._templates[1]

    @property
    def html_template(self):
        return self._templates[2]

    @classmethod
    def get_default(cls):
        try:
            return cls.objects.order_by('-date_create').all()[0]
        except IndexError:
            return None


class SubscriptionGenerator(ABC):
    """
    Interface for subscription generators.
    """
    @abstractmethod
    def generate_subscriptions(self, newsletter: Newsletter) -> list[tuple[str, str]]:
        """
        :param newsletter: the newsletter for which we are generating the subscription list
        :return: a list of (name, email)
        """
        raise NotImplementedError()

    @abstractmethod
    def find_subscription(self, newsletter: Newsletter, email: str) -> Optional[tuple[str, str]]:
        """
        Looks up a single address, so that it does not take generating the whole list.
        It must agree with `generate_subscriptions`: the same address, compared case-insensitively.

        :param newsletter: the newsletter for which we are looking the address up
        :param email: the address to look for
        :return: the (name, email) that `generate_subscriptions` would include for it, or None
        """
        raise NotImplementedError()


def get_render_context(message=None, date=None, site=None, newsletter=None, submission=None, subscription=None,
                       attachment_links=False):
    site = site or (submission and submission.get_site()) or Site.objects.get_current()
    site_http = 'https' if newsletter_settings.USE_HTTPS else 'http'
    return {
        'message': message,
        'newsletter': newsletter or (message and message.newsletter),
        'subscription': subscription,
        'submission': submission,
        'site': site,
        'site_http': site_http,
        'site_url': f'{site_http}://{site.domain}',
        'date': date or now(),
        'attachment_links': attachment_links,
        'STATIC_URL': settings.STATIC_URL,
        'MEDIA_URL': settings.MEDIA_URL,
        'thumbnail_template': newsletter_settings.THUMBNAIL_TEMPLATE,
        'thumbnail_quality': newsletter_settings.THUMBNAIL_QUALITY,
    }


def render_message(message, date=None, site=None, submission=None, subscription=None, attachment_links=False):
    context = get_render_context(
        message=message,
        date=date,
        site=site,
        submission=submission,
        subscription=subscription,
        attachment_links=attachment_links
    )
    subject = message.subject_template.render(context)
    text = message.text_template.render(context)
    html = message.html_template.render(context) \
        if message.html_template else None
    return subject.strip(), text.strip(), html and html.strip()


class Submission(models.Model):
    """
    Submission represents a particular Message as it is being submitted
    to a list of Subscribers. This is where actual queueing and submission
    happen.
    """
    class Meta:
        verbose_name = _('submission')
        verbose_name_plural = _('submissions')

    def __str__(self):
        return _("%(newsletter)s on %(publish_date)s") % {
            'newsletter': self.message,
            'publish_date': self.publish_date
        }

    def get_site(self) -> Site:
        return self.site or Site.objects.get_current()

    @cached_property
    def extra_headers(self):
        return {
            'List-Unsubscribe': '{}://{}{}'.format(
                'https' if newsletter_settings.USE_HTTPS else 'http',
                self.get_site().domain,
                reverse('newsletter_unsubscribe_request',
                        args=[self.message.newsletter.slug])
            ),
        }

    def get_subscriptions(self) -> list[Subscription]:
        subscriptions = list(self.subscriptions.filter(subscribed=True).all())
        if subscription_generator := self.newsletter.get_subscription_generator():
            already_subscribed = {s.email.lower() for s in subscriptions}
            unsubscribed = {s.email.lower() for s in self.newsletter.subscription_set.filter(unsubscribed=True).all()}
            dynamic_subscriptions = subscription_generator.generate_subscriptions(self.newsletter)
            logger.info(
                gettext("Dynamically generated %(count)d subscriptions"),
                {'count': len(dynamic_subscriptions)}
            )
            for name, email in dynamic_subscriptions:
                key = email.lower()
                if key in already_subscribed or key in unsubscribed:
                    continue
                subscriptions.append(
                    Subscription(newsletter=self.newsletter, name=name, email=email, subscribed=True)
                )
                already_subscribed.add(key)
        return subscriptions

    def submit(self):
        subscriptions = self.get_subscriptions()
        logger.info(
            gettext("Submitting %(submission)s to %(count)d people"),
            {'submission': self, 'count': len(subscriptions)}
        )

        assert self.publish_date < now(), \
            'Something smells fishy; submission time in future.'

        # Read the mailer before marking the submission as sending,
        # so a bad NEWSLETTER_MAILER raises before the submission is saved as sending.
        # TODO: Validate NEWSLETTER_MAILER and other settings at startup.
        _ = newsletter_settings.MAILER

        self.sending = True
        self.save()

        try:
            for idx, subscription in enumerate(subscriptions, start=1):
                if hasattr(settings, 'NEWSLETTER_EMAIL_DELAY'):
                    time.sleep(settings.NEWSLETTER_EMAIL_DELAY)
                if hasattr(settings, 'NEWSLETTER_BATCH_SIZE') and settings.NEWSLETTER_BATCH_SIZE > 0:
                    if idx % settings.NEWSLETTER_BATCH_SIZE == 0:
                        time.sleep(settings.NEWSLETTER_BATCH_DELAY)
                self.send_message(subscription)
            self.sent = True

        finally:
            self.sending = False
            self.save()

    def get_message(self, subscription):
        subject, text, html = render_message(
            self.message,
            date=self.publish_date,
            submission=self,
            subscription=subscription
        )

        message = EmailMultiAlternatives(
            subject, text,
            from_email=self.newsletter.get_sender(),
            to=[subscription.get_recipient()],
            headers=self.extra_headers,
        )

        attachments = Attachment.objects.filter(message_id=self.message.id)

        for attachment in attachments:
            with attachment.file.open('rb') as f:
                content = f.read()
                message.attach(attachment.file.name, content)

        if html:
            message.attach_alternative(html, "text/html")
        return message

    def send_message(self, subscription):
        logger.debug(
            gettext('Submitting message to: %s.'),
            subscription
        )

        message = self.get_message(subscription)
        mailer = newsletter_settings.MAILER
        try:
            if mailer:
                message.send(using=mailer)
            else:
                message.send()
        except Exception as e:
            # TODO: Test coverage for this branch.
            logger.error(
                gettext('Message %(subscription)s failed '
                        'with error: %(error)s'),
                {'subscription': subscription,
                 'error': e}
            )

    @classmethod
    def submit_queue(cls):
        todo = cls.objects.filter(
            prepared=True, sent=False, sending=False,
            publish_date__lt=now()
        )

        for submission in todo:
            submission.submit()

    @classmethod
    def from_message(cls, message, site=None):
        logger.debug(gettext('Submission of message %s'), message)
        submission = cls()
        submission.message = message
        submission.newsletter = message.newsletter
        submission.site = site or Site.objects.get_current()
        submission.full_clean()
        submission.save()
        submission.subscriptions.set(message.newsletter.get_subscriptions())
        return submission

    def clean(self):
        super().clean()

        newsletter = self.message.newsletter
        if newsletter is None:
            newsletter = self.newsletter

        sites = {site.id for site in newsletter.site.all()}

        if len(sites) > 0:
            if self.site is not None and self.site.id not in sites:
                raise ValidationError(
                    {'site': _("Site must be one of sites associated with the newsletter")}
                )
            elif self.site is None:
                raise ValidationError(
                    {'site': _("Site cannot be empty when the newsletter has associated sites")}
                )

    def save(self, **kwargs):
        """ Set the newsletter from associated message upon saving. """
        assert self.message.newsletter

        self.newsletter = self.message.newsletter

        return super().save()

    def get_absolute_url(self):
        assert self.newsletter.slug
        assert self.message.slug

        # The archive view reads the date in the url in the default time
        # zone, so build the url from the local date, not the UTC one.
        publish_date = self.publish_date
        if settings.USE_TZ and timezone.is_aware(publish_date):
            publish_date = timezone.localtime(
                publish_date, timezone.get_default_timezone()
            )

        return reverse(
            'newsletter_archive_detail', kwargs={
                'newsletter_slug': self.newsletter.slug,
                'year': publish_date.year,
                'month': publish_date.month,
                'day': publish_date.day,
                'slug': self.message.slug
            }
        )

    # Since multiple sites might be creating multiple submissions, we must track which one this belongs to
    # And it must be in the subset for the eligible ones of the newsletter
    # If not set, then the current site will be used
    site = models.ForeignKey(
        Site,
        verbose_name=_("Site for this submission"),
        on_delete=models.CASCADE,
        null=True,
        blank=True
    )

    newsletter = models.ForeignKey(
        Newsletter, verbose_name=_('newsletter'), editable=False,
        on_delete=models.CASCADE
    )
    message = models.ForeignKey(
        Message, verbose_name=_('message'), editable=True, null=False,
        on_delete=models.CASCADE
    )

    subscriptions = models.ManyToManyField(
        'Subscription',
        help_text=_('If you select none, the system will automatically find '
                    'the subscribers for you.'),
        blank=True, db_index=True, verbose_name=_('recipients'),
        limit_choices_to={'subscribed': True}
    )

    publish_date = models.DateTimeField(
        verbose_name=_('publication date'), blank=True, null=True,
        default=now, db_index=True
    )
    publish = models.BooleanField(
        default=True, verbose_name=_('publish'),
        help_text=_('Publish in archive.'), db_index=True
    )

    prepared = models.BooleanField(
        default=False, verbose_name=_('prepared'),
        db_index=True, editable=False
    )
    sent = models.BooleanField(
        default=False, verbose_name=_('sent'),
        db_index=True, editable=False
    )
    sending = models.BooleanField(
        default=False, verbose_name=_('sending'),
        db_index=True, editable=False
    )


def get_address(name, email):
    return formataddr((name, email)) if name else email
