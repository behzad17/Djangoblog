from django.test import TestCase
from .forms import CommentForm


class TestCommentForm(TestCase):

    def test_form_is_valid(self):
        comment_form = CommentForm({'body': 'This is a great post'})
        self.assertTrue(comment_form.is_valid(), msg="Form is invalid")
    
    def test_form_is_invalid(self):
        comment_form = CommentForm({'body': ''})
        self.assertFalse(comment_form.is_valid(), msg="Form is valid")
    def test_persian_body_label_and_hidden_spam_trap(self):
        form = CommentForm({'body': 'سلام', 'honeypot': 'spam'})
        self.assertEqual(form.fields['body'].label, 'نظر')
        self.assertTrue(form.fields['honeypot'].widget.attrs['hidden'])
        self.assertEqual(form.fields['honeypot'].widget.attrs['tabindex'], '-1')
        self.assertFalse(form.is_valid())
        self.assertEqual(form.errors.as_data()['honeypot'][0].code, 'spam_detected')
