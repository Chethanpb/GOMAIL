from django import forms

from .models import Label


class ComposeForm(forms.Form):
    draft_id = forms.UUIDField(widget=forms.HiddenInput)
    version = forms.IntegerField(min_value=0, widget=forms.HiddenInput)
    source = forms.IntegerField(required=False, min_value=1, widget=forms.HiddenInput)
    mode = forms.ChoiceField(
        choices=[("reply", "Reply"), ("reply-all", "Reply all"), ("forward", "Forward")],
        required=False,
        widget=forms.HiddenInput,
    )
    to = forms.CharField(max_length=2000, required=False)
    cc = forms.CharField(max_length=2000, required=False)
    bcc = forms.CharField(max_length=2000, required=False)
    subject = forms.CharField(max_length=200, required=False)
    body = forms.CharField(
        max_length=100000,
        required=False,
        strip=False,
        widget=forms.Textarea(attrs={"placeholder": "Write your message…"}),
    )


class LabelForm(forms.ModelForm):
    class Meta:
        model = Label
        fields = ["name", "color"]
