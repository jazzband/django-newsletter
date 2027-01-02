Changes
=======

Unreleased
----------
- Improve performance of lookup in dynamically generated subscriptions. Subscription generators must implement ``find_subscription(newsletter, email)`` (breaking for existing generators)
- Require POST for logged-in confirmations. Custom newsletter list templates need updating (see upgrading notes).
- Skip importing addresses that were unsubscribed.
- Prevent unnecessary premature creation of Subscription objects when viewing newsletters
- Prevent duplicates when adding or editing subscribers in the admin.
- Prevent duplicates by making subscription matching case insensitive.
- Prevent duplicates on import by activating an unconfirmed address instead of creating a new subscription
- Remove dependency on sorl-thumbnail in the initial migration (#426)
- Remove HTML-escaping in plain text templates (#315). Overridden ``.txt`` templates need updating (see upgrading notes).
- Fix archive urls of submissions published around midnight when ``TIME_ZONE`` is not UTC (#274)

1.3.0 (2026-10-28)
------------------
- Add support for Django 6.1
- Add support for Python 3.14 and 3.15
- Add NEWSLETTER_MAILER setting to send newsletters through a separate mailer (Django 6.1+)
- Add NEWSLETTER_THUMBNAIL_QUALITY setting (defaults to 95)
- Add NEWSLETTER_VALIDATE_NO_USER setting to skip checking if the email belongs to a user
- Add no-thumbnail as supported thumbnailer
- Add image_use_original field to skip thumbnailing (Need to update your message.html template to use it)
- Fix image_thumbnail_size to keep dimensions when image_thumbnail_width is not set
- Fix unsubscribing from a dynamically generated newsletter when logged in
- Make dynamic subscription deduplicating case insensitive

1.2.1 (2025-12-03)
------------------
- Fix NotImplementedError in S3/remote storage attachment (#413)

1.2 (2025-10-03)
----------------

- Dynamic subscription generation
- Add multi-site capability (#266)
- Add option to enable/disable unsubscribe in Newsletter
- Add option for displaying images below the article text
- Add NEWSLETTTER_USE_HTTPS setting to produce https urls (defaults to True)
- Fix problems with recipient's name by using python's formataddr
- Fix missing site domain in thumbnail templates

1.1 (2025-09-07)
----------------

- Drop support for Python <3.9
- Add support for Python 3.13
- Add support for Django 5.2
- Add setting to configure thumbnail size
- Fix thumbnail template not found error
- Fix bug in Subscription admin actions
- Replace deprecated ldif3 library with python-ldap
- Remove optional libraries from requirements (python-ldap, unicodecsv, python-card-me)

1.0 (2024-12-11)
----------------

- Drop support for Django <4.2
- Drop support for Python <3.8
- Add support for Django 4.2, 5.0, 5.1
- Add support for Python 3.10, 3.11, 3.12
- Fix Compatibility issues with Django 5.1
- Configurable thumbnailing, dropping hard sorl-thumbnail (#304).
- File attachments for messages (#334).
- Drop surlex dependency improved `path()` and `re_path()` (#339).

0.9.1 (2020-05-18)
------------------

- Drop support for Django 1.11 LTS and Python 3.4 and 2.7.
- Updated translations.

0.9 (2019-02-19)
----------------

- Upgrade to sorl-thumbnail 12.6.2, remove install workaround.
- Update several dependencies (waitress, Django) due to security issues.


0.9b1 (2019-01-11)
------------------

- Support for Django Django 1.11.x (#294), 2.2.x (#295) and 3.0.x (#296).
- Added missing migration (#282).
- Update several dependencies due to security issues.
- Python 3.8 support.

0.8b1 (2018-11-17)
------------------

- Django 2.1 support (#257).
- Python 3.7 support (#256).

0.7 (2018-07-13)
------------------

- Fixed security issue allowing subscription without confirmation (#108).
- Updated locales (ar, de).
- Proper default Newsletter for Message, fixes #224.
- Instructions for embedding a sign-up form (#250).
- Migration issue with Django 2.0 (#254).
- Miscellaneous documentation improvements.

0.7b2 (2018-03-25)
------------------

- Drop support for deprecated Django 1.10.
- Introduce `submit_newsletter` management command, deprecating cron job and
  dropping `django-extensions` dependency.

- Fix for encoding of non-ASCII recipient names for Django < 1.9 (#244).
- Allow programmatic access Article and Submission save() methods (#246).

0.7b1 (2017-11-16)
------------------

- Support for Django 1.10, 1.11 and tentative support for 2.0.
- Drop support for Django 1.9.
- Added support for Python 3.6.

- Isolated the send_message process in anticipation of dropping of
  django-extensions dependency (#39).
- Custom ArticleFormSet for improved Article sortorder, hidden
  by default. (#194)
- Move tests to separate directory, exclude from binaries and use
  Django's native test runner. (#206)
- Cleanup of form validation. (#209)
- Settings for delays between emails, batches and the size of batches. (#223)
- Add missing translatable strings in templates. (#220)
- Added translations for es, el_GR.
- Updated translations for fa, fr, nl.

Security fixes
^^^^^^^^^^^^^^

- Don’t leak username in unsubscribe form.
- Use Django’s crypto code to generate random code.

Small fixes
^^^^^^^^^^^

- Add MySQL contrib to export list of subscribers.
- Add note about EMAIL_* settings in installation docs.
- Added test for `Message.__str__`.
- Warnings when files cannot be read in setup.py.
- Move test requirements to their approriate place. Closes (#190)
- Note on upgrading from <0.5.
- Added documentation on premailers. Closes (#178)
- Display email on import confirmation page.
- Fix broken links in requirements. (#205)
- Move Pillow to requirements, fixes (#202).
- Add a second subscription for mailing tests.
- Require Django 1.8.18 (latest point release).
- HTML5 doctype for default templates.

0.6 (2016-02-02)
----------------

- Added support for Django 1.8 and 1.9, and dropped support for older versions.
- Added support for native Django migrations, replacing South migrations.
- Added Python 3.4/3.5 support and dropped Python 2.6 support.
- Replaced IPAddressField by GenericIPAddressField (#131).
- Fixed addresses serialization with JSON-based sessions (#104).
- Add List-Unsubscribe header to sent messages (#169).
- Added Polish and Brazilian Portuguese translations.
- Significantly improved test coverage.

Small fixes
^^^^^^^^^^^

- Submission admin always takes last message (#170).
- Check that user has "add_subscription" permission when importing subscriptions (#128).
- Fix for Submission.publish_date default value (#125).
- Change subscription status in admin to radio field (#122).
- Make the Submissions list display the Publish date and time with respect to the server's timezone (#112).
- Several smaller issues: #107, #121, #123

0.5.2 (2014-05-01)
------------------

- Additional locale support: Arabic, Czech, French and Islandic
- Run tests on Django 1.7 beta and Python 3.3 (but allow failure)

0.5.1 (2013-11-21)
------------------

- Added Italian translation, thanks to azanibellato.
- Support for pluggable/custom user models (#101).
- Proper Sphinx documentation with autodoc on Read the Docs (#90).
- Compatibility with Django 1.6 thanks to @jnss (#97).
- Include default message templates in package (#95).
- Fix database to template file migration for non-ASCII characters (#94).
- Fix small issues with vCard imports (mainly mimetype-related).

0.5 (2013-10-03)
----------------

- Added proxy for app-specific settings.
- Optional skipping of email confirmation in views (`CONFIRM_EMAIL_<ACTION>`).
- Russian translation (contributed by ak3n).
- Added explicit HTML toogle to Newsletter model.
- Fix JavaScript submit link on "Add submission", ported to use jQuery.
- Replacement of remaining function based views with class based equivalents.
- Move message templates from database to files.

0.4.1 (2013-04-15)
------------------

- Started keeping a decent history file. (Finally...)
- Support Django 1.5; make use of class based generic views
- Drop Django 1.3 and Python 2.5 support.
- 100% test coverage for views
- Farsi translations (contributed by rohamn)
- French translations (contributed by smalter)
- Admin actions for subscribing/unsubscribing (contributed by jnns)
- Introduced django-webtest for some tests
- Exempt previews from XFrame protection (fixes #54)

0.4 (2012-11-20)
----------------

- Major code cleanup; PEP8, imports, restructuring, removal of legacy code
- Improved testing throgh Travis and better test coverage
- South migrations
- Added German translation (contributed by jnns)
- WYSIWYG editor is now optional and pluggable, Imperavi and TinyMCE supported
- Timezone-aware date-times when Django 1.4 is used
- Ue of Django 1.3's messages framework
- Many small bugfixes (see GitHub issues)
- Drop support for Django 1.2
- Automatic detection of charset, encoding and dialect for CSV import
- Much cleaner log messages with proper message substitution
- Use Django's staticfiles contrib for static assets in admin interface
- Use surlex for more readable URL templates
- Use sorl-thumbnail for article images and default templates
