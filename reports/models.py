"""Member 4: the database model for community weather reports."""
import uuid

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from . import rules


class CommunityReport(models.Model):
    """One person's report of the weather where they are, such as heavy rain or fog.

    Reports are short-lived: the API shows them for 6 hours and keeps at most 500.
    """

    class Kind(models.TextChoices):
        CLEAR = 'clear', 'Clear sky'
        RAIN = 'rain', 'Rain'
        HEAVY_RAIN = 'heavyRain', 'Heavy rain'
        WATERLOGGING = 'waterlogging', 'Waterlogging'
        STORM = 'storm', 'Storm'
        FOG = 'fog', 'Fog'
        HEAT = 'heat', 'Heat'
        DUST = 'dust', 'Dust'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    kind = models.CharField(max_length=20, choices=Kind.choices)
    note = models.CharField(max_length=rules.MAX_NOTE, blank=True)
    name = models.CharField('display name', max_length=rules.MAX_NAME, blank=True)
    place = models.CharField(max_length=rules.MAX_PLACE, blank=True)
    lat = models.FloatField('latitude', validators=[MinValueValidator(-90), MaxValueValidator(90)])
    lon = models.FloatField('longitude', validators=[MinValueValidator(-180), MaxValueValidator(180)])
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    confirms = models.PositiveIntegerField('confirmations', default=0)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'community report'

    def __str__(self):
        return f'{self.get_kind_display()} near {self.place or f"{self.lat}, {self.lon}"}'

    def to_dict(self, km=None):
        """The JSON shape the app's JavaScript expects."""
        data = {
            'id': str(self.id),
            'type': self.kind,
            'note': self.note,
            'name': self.name,
            'place': self.place,
            'lat': self.lat,
            'lon': self.lon,
            'at': int(self.created_at.timestamp() * 1000),
            'confirms': self.confirms,
        }
        if km is not None:
            data['km'] = km
        return data
