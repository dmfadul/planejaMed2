import datetime
from core.models import User
from vacations.models import Vacation
from rest_framework import serializers
from shifts.models import Center, Month, Shift
from django.utils import timezone
from django.shortcuts import get_object_or_404
from django.utils.translation import gettext_lazy as _
from user_requests.models import (
    UserRequest,
    VacationRequest,
    Notification,
    IncludeRequestData
)


def _check_vacation_entitlement(user: User, start_date: datetime.date):
    from core.constants import VACATION_RULES
    """Check if the user is entitled to request vacation based on their joining date and rules."""
    
    first_date = user.compliant_since
    if first_date is None:
        raise serializers.ValidationError("Você não tem direito a férias ainda.")
    
    diff_months = (start_date.year - first_date.year) * 12 + (start_date.month - first_date.month)
    min_months = VACATION_RULES.get('minimum_months_worked', 0)

    if diff_months < min_months:
        raise serializers.ValidationError(
            f"""Não foi atingido o tempo mínimo ({min_months} meses) para férias.
            O usuário está em conformidade desde {first_date.strftime('%m/%Y')}"""
        )
    return 0

def _unused_vacation_days(user: User, year: int) -> int:
    from core.constants import VACATION_RULES

    previous_vacations = Vacation.objects.filter(
    user=user,
    vacation_type=Vacation.VacationType.REGULAR,
    status=Vacation.VacationStatus.APPROVED,
    start_date__year=year
    )

    if len(previous_vacations) >= VACATION_RULES.get('max_split'):
        return -1  # Indicates no more vacations can be requested this year

    total_days_taken = sum(v.duration_days for v in previous_vacations)
    return VACATION_RULES.get('duration_days') - total_days_taken


class VacationRequestSerializer(serializers.ModelSerializer):
    requester = serializers.HiddenField(default=serializers.CurrentUserDefault())
    requestee = serializers.HiddenField(default=None)
    responder = serializers.HiddenField(default=None)
    
    start_date = serializers.DateField()
    end_date = serializers.DateField()

    request_type = serializers.ChoiceField(choices=Vacation.VacationType.choices)

    class Meta:
        model = VacationRequest
        fields = [
            "start_date", "end_date", "request_type",
            # included but not writable (returned in the response)
            "id", "created_at", "is_open", "is_approved", "closing_date",
            "requester", "requestee", "responder",
        ]
        read_only_fields = [
            "id", "created_at", "is_open", "is_approved", "closing_date",
            "requestee", "responder",
        ]
    
    def validate(self, attrs):
        from core.constants import VACATION_RULES

        mode = self.context.get("mode", "solicitation")
        requester = attrs.get('requester')
        start_date = attrs.get('start_date')
        end_date = attrs.get('end_date')
        request_type = attrs.get('request_type')
        duration = (end_date - start_date).days + 1

        if requester.is_invisible:
            raise serializers.ValidationError("SysAdmins cannot request vacations.")
    
        if not requester.is_active:
            raise serializers.ValidationError("Inactive users cannot request vacations.")
        
        if start_date < datetime.date.today():
            raise serializers.ValidationError("A data de início não pode estar no passado.")
        
        if duration <= 0:
            raise serializers.ValidationError("A data de início deve ser anterior à data de término.")

        if mode == "registry":
            # In registry mode, skip entitlement and availability checks
            return attrs

        if duration > VACATION_RULES.get('duration_days'):
            raise serializers.ValidationError(
                f"Você não pode solicitar mais de {VACATION_RULES.get('duration_days')} dias de férias."
            )
      
        if not requester.has_pre_approved_vacation:
            _check_vacation_entitlement(requester, start_date)
            # TODO: finish this function. If the user is not entitled to vacation, raise ValidationError

        if not request_type == Vacation.VacationType.SICK:
            available_days = _unused_vacation_days(requester, start_date.year)
            if available_days == -1:
                raise serializers.ValidationError(
                    f"""Você já tirou o número máximo de
                    divisões de férias ({VACATION_RULES.get('max_split')}) este ano."""
                )
            if available_days == 0:
                raise serializers.ValidationError("Você não tem mais dias de férias restantes este ano.")
            
            if duration > available_days:
                raise serializers.ValidationError(
                    f"Você só tem {available_days} dias de férias restantes este ano."
                )

        return attrs
    

# class UserRequestSerializer(serializers.ModelSerializer):    
#     class Meta:
#         model = UserRequest
#         fields = '__all__'
#         validators = [
#             UniqueTogetherValidator(
#                 queryset=UserRequest.objects.filter(is_open=True),
#                 fields=('requester', 'request_type', 'shift', 'start_hour', 'end_hour'),
#                 message="Você tem um pedido aberto para este horário."  # your custom text
#             )
#         ]


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = '__all__'

    def to_representation(self, instance):
        data = super().to_representation(instance)

        viewer_id = self.context.get('viewer_id')
        if viewer_id:
            fresh = instance.render(viewer_id)
            data["body"] = fresh["body"]

        return data
    

class IncomingUserRequestSerializer(serializers.Serializer):
    ACTIONS = ("ask_for_donation", "offer_donation", "open_offer", "include", "exclude")

    action = serializers.ChoiceField(choices=ACTIONS)
    cardCRM = serializers.CharField(max_length=10, required=False, allow_blank=True, allow_null=True)
    center = serializers.SlugField(max_length=10, required=False, allow_blank=True)
    day = serializers.IntegerField(min_value=1, max_value=31, required=False)
    shift = serializers.CharField(max_length=10, required=False, allow_blank=True)
    startHour = serializers.IntegerField(min_value=0, max_value=23, required=False, allow_null=True)
    endHour = serializers.IntegerField(min_value=0, max_value=23, required=False, allow_null=True)    
    
    month = serializers.IntegerField(
        min_value=1,
        max_value=12,
        required=False,
        allow_null=True,
    )

    def validate(self, attrs):
        request = self.context['request']
        action = attrs['action']
        center_abbr = attrs.get('center')
        shift_raw = attrs.get('shift')
        day = attrs.get('day')
        
        # Resolve center if provided/required
        center = None
        if action in ("include"):
            if not center_abbr:
                raise serializers.ValidationError({"center": _("Centro é obrigatório para inclusão.")})
            center = get_object_or_404(Center, abbreviation=center_abbr)

        # resolve users (requester/requestee/donor/donee/audience) by action
        requester = request.user
        requestee = None
        donor = None
        donee = None 
        audience = 'individual'
         
        crm = attrs.get('cardCRM')
        if not crm and action in ("ask_for_donation", "offer_donation"):
            raise serializers.ValidationError({"cardCRM": _("CRM é obrigatório para doações.")})
        elif not crm:
            crm = requester.crm
        other_user = get_object_or_404(User, crm=crm)

        if action in ("ask_for_donation", "offer_donation"):
            requestee = other_user
        elif action in ("include", "exclude"):
            requestee = None # requestee are Admin in these cases
            audience = 'admins'

        if action == "ask_for_donation":
            donor, donee = requestee, requester
            request_type = UserRequest.RequestType.DONATION
        elif action == "offer_donation":
            donor, donee = requester, requestee
            request_type = UserRequest.RequestType.DONATION
        elif action == "open_offer":
            donor, donee = requester, None
            request_type = UserRequest.RequestType.DONATION
            audience = 'all_users'
        elif action == "exclude":
            donor, donee = other_user, None
            request_type = UserRequest.RequestType.EXCLUDE
        elif action == "include":
            donor, donee = None, other_user
            request_type = UserRequest.RequestType.INCLUDE
        else:
            raise serializers.ValidationError({"action": _("Ação inválida.")})
        
        if requester == requestee:
            raise serializers.ValidationError({"non_field_errors": _("Você não pode fazer um pedido para si mesmo.")})

        if donor and (donor.is_invisible or not donor.is_active):
            raise serializers.ValidationError({"non_field_errors": _("Doador indisponível.")})
        
        if donee and (donee.is_invisible or not donee.is_active):
            raise serializers.ValidationError({"non_field_errors": _("Beneficiário indisponível.")})

        # resolve shift/start_hour/end_hour normalization
        if not shift_raw:
            raise serializers.ValidationError({"shift": _("Turno é obrigatório para inclusão.")})
        
        shift = None
        start_hr, end_hr = attrs.get('startHour'), attrs.get('endHour')
        if not action == 'include':
            shift = get_object_or_404(Shift, id=int(shift_raw))
        elif not shift_raw == '-':
            start_hr, end_hr = Shift.convert_to_hours(shift_raw)        

        if not action == 'include' and not shift:
            raise serializers.ValidationError({"shift": _("Turno não encontrado.")})

        if not action == 'include' and not shift.month == Month.get_current():
            raise serializers.ValidationError({"shift": _("Turno não pertence ao mês atual.")})
        
        if (action == "open_offer") and ((shift.date_time - timezone.now()) < datetime.timedelta(hours=24)):
            raise serializers.ValidationError({"shift": _("Ofertas abertas devem ser feitas com pelo menos 24 horas de antecedência.")})
        
        # conflict check for actions that place someone on a schedule
        if action in ("include", "ask_for_donation", "offer_donation"):
            month = attrs.get('month')
            current_month = Month.get_current()
            if month is None:
                month_obj = current_month
            else:
                # resolve the number against the current/future months, so a
                # request for January made in December finds next year's month
                month_obj = Month.objects.from_number(int(month))
                if month_obj is None:
                    raise serializers.ValidationError({"month": _("Mês não encontrado.")})

            conflict = Shift.check_conflict(
                doctor=donee,
                month=month_obj,
                day=shift.day if shift else attrs.get('day'),
                start_time=start_hr,
                end_time=end_hr,
            )

            if conflict:
                raise serializers.ValidationError({
                    "conflito": (
                        f"O usuário {getattr(donee, 'name', donee)} já está no centro "
                        f"{conflict.center.abbreviation} no dia {conflict.day}."
                    )
                })
        # For include, validate the extra payload now so the service can trust it
        include_payload = None
        if action == "include":
            include_payload = {
                "center": center.id,
                "month": month_obj.id,
                "day": attrs.get('day'),
            }

        # For include, validate the extra payload now so the service can trust it
        req_data = {
            "request_type": request_type,
            "requester": requester,
            "requestee": requestee,
            "donor": donor,
            "donee": donee,
            "audience": audience,
            "shift": shift,
            "start_hour": start_hr,
            "end_hour": end_hr,
            "include_payload": include_payload,
            "action": action,
        }

        # Test for duplicate requests of the same type and time for the requester
        if request_type == UserRequest.RequestType.INCLUDE:
            if UserRequest.objects.filter(
                requester=requester,
                request_type=UserRequest.RequestType.INCLUDE,
                is_open=True,
                include_data__center=center,
                include_data__month=month_obj,
                include_data__day=day,
                start_hour=start_hr,
                end_hour=end_hr
            ).exists():
                raise serializers.ValidationError(
                    {"non_field_errors": _("""Você já tem um pedido de inclusão aberto para este centro e dia.
                                            Por favor, aguarde a resposta ou cancele o pedido existente antes de criar um novo.""")}
                )
        else:    
            if UserRequest.objects.filter(
                requester=requester,
                request_type=request_type,
                shift=shift,
                start_hour=start_hr,
                end_hour=end_hr,
                is_open=True
            ).exists():
                raise serializers.ValidationError(
                    {"non_field_errors": _("""Você já tem um pedido aberto para este horário.
                                            Por favor, aguarde a resposta ou cancele o pedido existente antes de criar um novo.""")}
                )

        return req_data
    
class OutUserRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserRequest
        fields = ("id", "request_type", "created_at")


class IncludeRequestDataSerializer(serializers.ModelSerializer):    
    class Meta:
        model = IncludeRequestData
        fields = ('center', 'month', 'day')