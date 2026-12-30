=========
Upgrading
=========

Unreleased: Subscription generators need ``find_subscription``
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

``SubscriptionGenerator`` subclasses must implement ``find_subscription(newsletter, email)``,
returning the matching ``(name, email)`` entry or ``None``. Otherwise the newsletter fails to load the generator.

Unreleased: Logged-in confirmations require POST
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

The logged-in subscribe and unsubscribe confirmation URLs only change the subscription on POST.
Integrations that called them with GET must send a POST with a CSRF token.

Unreleased: Newsletter list forms
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Overridden ``newsletter/newsletter_list.html`` templates must render ``{{ form.newsletter }}``
instead of ``{{ form.id }}`` in each form.

Unreleased: Plain text emails are no longer HTML-escaped
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

The default ``.txt`` templates now turn off HTML escaping, so characters such as ``&`` in titles and names
are no longer sent as ``&amp;``. If you have overridden ``.txt`` templates, you must make the same change:
wrap their content in ``{% autoescape off %}`` and ``{% endautoescape %}``. Don't do this in ``.html`` templates.

1.3.0: ``validate_email_nouser`` renamed
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

We have renamed ``newsletter.validators.validate_email_nouser`` to ``validate_email_no_user``.
Custom forms that import the validator must use the new name.
The validator now accepts every address when ``NEWSLETTER_VALIDATE_NO_USER`` is ``False``.

1.3.0: Original images and thumbnail quality
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Articles have a new *use original image* option that sends the uploaded image instead of a thumbnail.
To support it, the default ``message.html`` uses ``{% include article.thumbnail_template %}``
instead of ``{% include thumbnail_template %}``. Overridden ``message.html`` templates keep working,
but ignore the option until they make the same change.

Thumbnails are now generated with the quality set by ``NEWSLETTER_THUMBNAIL_QUALITY``, which defaults to 95.
Overridden templates in ``newsletter/message/thumbnail/`` must pass ``quality=thumbnail_quality``
to the ``thumbnail`` tag to use it, as the default templates do.

1.2: HTTPS links
^^^^^^^^^^^^^^^^

Links in emails now use ``https``. Set ``NEWSLETTER_USE_HTTPS = False`` if your site doesn't serve HTTPS.
In overridden email templates, replace ``http://{{ site.domain }}`` with ``{{ site_url }}``,
and put ``{{ site_url }}`` before the image URL in thumbnail templates.

1.2: New message options
^^^^^^^^^^^^^^^^^^^^^^^^

Overridden ``message.html`` and ``message.txt`` templates must check ``newsletter.enable_unsubscribe``
before showing the unsubscribe link, and ``article.image_below_text`` to place the image.
See the default templates.

1.2: Multiple sites
^^^^^^^^^^^^^^^^^^^

The ``Newsletter.on_site`` manager was removed. Filter on the ``site`` field instead.
Existing submissions have an empty new ``site`` field, so choose a site when you next save one in the admin.

1.1: Python 3.9 and optional import libraries
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

django-newsletter now requires Python 3.9 or later.

The libraries for importing subscribers are no longer installed with django-newsletter.
Install the ones for the formats you import:

* CSV: ``unicodecsv``
* vCard: ``python-card-me``
* LDIF: ``python-ldap``, which replaces ``ldif3``

1.1: Thumbnail size per article
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Articles have a new *image thumbnail width* field. The default thumbnail templates pass
``article.image_thumbnail_size`` to the ``thumbnail`` tag instead of a fixed ``"200x200"``.
Overridden templates in ``newsletter/message/thumbnail/`` must make the same change to use the field.

1.0: Django 4.2 and Python 3.8
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

django-newsletter now requires Django 4.2 or later and Python 3.8 or later.

Migration ``0009`` changes the primary keys of all django-newsletter tables to 64-bit ``BigAutoField``.

1.0: Choose a thumbnail application
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

sorl-thumbnail is no longer a dependency. Install `sorl-thumbnail <https://pypi.org/project/sorl-thumbnail/>`_
or `easy-thumbnails <https://pypi.org/project/easy-thumbnails/>`_ yourself, add it to ``INSTALLED_APPS``
and select it in your settings::

    NEWSLETTER_THUMBNAIL = 'sorl-thumbnail'  # or 'easy-thumbnails'

Since 1.3.0 you can also use ``'no-thumbnail'`` to send images without a thumbnailing application.
See :doc:`settings`.

The default ``message.html`` no longer loads sorl-thumbnail's ``thumbnail`` tag. Instead it includes
``thumbnail_template``, which points to the template for the selected application in ``newsletter/message/thumbnail/``.
Overridden ``message.html`` templates that use sorl-thumbnail's tag only work while sorl-thumbnail is installed.
Replace the tag with ``{% include article.thumbnail_template %}``.

1.0: Attachments
^^^^^^^^^^^^^^^^

Messages can now have attachments, which are attached to every email sent.
In the online archive, the default ``message.html`` also lists links to the attachments
when ``attachment_links`` is set. Overridden ``message.html`` templates need the same block
to show those links. See the default template.

0.8b1 to 0.9.1: Django and Python versions
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

These versions only changed the supported versions:

* 0.8b1 requires Django 1.11 or later.
* 0.9.1 requires Django 2.2 or later, and no longer supports Python 2.7 and 3.4.

0.7: Management command instead of django-extensions cron job
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
In this version, we have deprecated support for the django-extensions cron
job. Hence, it will become necessary to update the crontab; whereas before
messages where submitted with the `runjobs hourly` cron job, this has now
become `submit_newsletter`.

0.6: Upgrading from South to Django Migrations
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
Based on https://docs.djangoproject.com/en/1.9/topics/migrations/#upgrading-from-south, the procedure should be:

1. Remove ``'south'`` from ``INSTALLED_APPS``.
2. Run ``python manage.py migrate --fake-initial``.

If you are upgrading from below 0.5, you need to upgrade to 0.5 first to
perform required South migrations before moving to 0.6.

0.5: Message templates in files
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
As of 0.5 message templates are living in the filesystem like normal files
instead of resorting in the EmailTemplate in the database. In most cases,
South should take care of writing your existing templates to disk and deleting
the database models.

0.4: South migrations
^^^^^^^^^^^^^^^^^^^^^
Since 5f79f40, the app makes use of `South <http://south.aeracode.org/>`_ for
schema migrations. As of this version, using South with django-newsletter
is the official recommendation and `installing it <http://south.readthedocs.org/en/latest/installation.html>`_ is easy.

When upgrading from a pre-South version of newsletter to a current
release (in a project for which South has been enabled), you might have to
fake the initial migration as the DB tables already exist. This can be done
by running the following command::

    ./manage.py migrate newsletter 0001 --fake
