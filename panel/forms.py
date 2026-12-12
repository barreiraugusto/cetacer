"""Formularios del panel.

Todos los widgets llevan la clase `campo` para que el CSS del panel los tome
sin repetir estilos por plantilla.
"""
from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.db.models import Q
from django.forms import inlineformset_factory

from contenido.models import EnlacePagina, Pagina
from cuentas.models import JERARQUIA, Rol, Usuario
from cursos.models import Categoria, Comision, ConfiguracionSitio, Curso, ImagenPortada


class BaseForm(forms.ModelForm):
    """Aplica las clases del panel a todos los widgets."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            widget = campo.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.setdefault("class", "casilla")
            elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
                widget.attrs.setdefault("class", "campo campo--select")
            elif isinstance(widget, forms.Textarea):
                widget.attrs.setdefault("class", "campo")
                widget.attrs.setdefault("rows", 3)
            else:
                widget.attrs.setdefault("class", "campo")
            if isinstance(widget, forms.DateInput):
                widget.input_type = "date"
            if isinstance(widget, forms.TimeInput):
                widget.input_type = "time"


class CategoriaForm(BaseForm):
    class Meta:
        model = Categoria
        fields = ["nombre", "resumen", "icono", "orden", "activa"]


class CursoForm(BaseForm):
    class Meta:
        model = Curso
        fields = [
            "categoria", "nombre", "nombre_corto", "precio", "precio_a_consultar", "duracion_horario",
            "requisitos", "descripcion", "orden", "activo",
        ]
        help_texts = {
            "precio": "Sólo el número. Ej: 405000",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # La web sólo muestra los cursos de categorías visibles: ofrecer una
        # oculta dejaba el curso «Visible» en el panel pero fuera de la web.
        # Al editar se conserva la que ya tiene, para no obligar a cambiarla.
        visibles = Q(activa=True)
        if self.instance.pk:
            visibles |= Q(pk=self.instance.categoria_id)
        self.fields["categoria"].queryset = Categoria.objects.filter(visibles)

    def clean(self):
        datos = super().clean()
        if not datos.get("precio_a_consultar") and datos.get("precio") in (None, ""):
            self.add_error(
                "precio",
                "Poné un precio o marcá «mostrar Consultar» para que la web no quede vacía.",
            )
        return datos


class FechaForm(BaseForm):
    class Meta:
        model = Comision
        fields = [
            "curso", "fecha_inicio", "fecha_fin", "hora_inicio", "hora_fin",
            "lugar", "visible", "completa",
        ]
        widgets = {
            # El selector de fecha del navegador sólo entiende año-mes-día.
            "fecha_inicio": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "fecha_fin": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "hora_inicio": forms.TimeInput(attrs={"type": "time"}),
            "hora_fin": forms.TimeInput(attrs={"type": "time"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["curso"].queryset = Curso.objects.select_related("categoria")

    def clean(self):
        datos = super().clean()
        inicio, fin = datos.get("fecha_inicio"), datos.get("fecha_fin")
        if inicio and fin and fin < inicio:
            self.add_error("fecha_fin", "La fecha de fin no puede ser anterior al inicio.")
        h1, h2 = datos.get("hora_inicio"), datos.get("hora_fin")
        if h1 and h2 and h2 <= h1:
            self.add_error("hora_fin", "El horario de fin debe ser posterior al de inicio.")
        return datos


class ConfiguracionForm(BaseForm):
    class Meta:
        model = ConfiguracionSitio
        exclude = []


class UsuarioForm(BaseForm):
    """Alta y edición de usuarios del panel, con el rol como un único desplegable."""

    rol = forms.ChoiceField(
        label="Rol en el panel",
        # Arranca sin ninguno elegido: si viniera el primero, guardar sin mirar
        # le daría Dirección a quien no tiene rol.
        choices=[("", "— Elegí un rol —")] + [(r.value, r.label) for r in JERARQUIA],
        widget=forms.Select(attrs={"class": "campo campo--select"}),
    )
    password1 = forms.CharField(
        label="Contraseña", required=False, widget=forms.PasswordInput(attrs={"class": "campo"}),
        help_text="Al editar, dejalo vacío para no cambiarla.",
    )
    password2 = forms.CharField(
        label="Repetir contraseña", required=False,
        widget=forms.PasswordInput(attrs={"class": "campo"}),
    )

    class Meta:
        model = Usuario
        fields = ["username", "first_name", "last_name", "email", "telefono", "dni", "cargo", "is_active"]
        labels = {"username": "Usuario", "first_name": "Nombre", "last_name": "Apellido"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            rol = self.instance.rol
            if rol:
                self.fields["rol"].initial = rol.value
        else:
            self.fields["password1"].required = True
            self.fields["password2"].required = True

    def clean(self):
        datos = super().clean()
        p1, p2 = datos.get("password1"), datos.get("password2")
        if p1 or p2:
            if p1 != p2:
                self.add_error("password2", "Las dos contraseñas no coinciden.")
            elif len(p1) < 8:
                self.add_error("password1", "Usá al menos 8 caracteres.")
        return datos

    def save(self, commit=True):
        usuario = super().save(commit=False)
        clave = self.cleaned_data.get("password1")
        if clave:
            usuario.set_password(clave)
        usuario.is_staff = False
        if commit:
            usuario.save()
            usuario.asignar_rol(self.cleaned_data["rol"])
        return usuario


class PaginaForm(BaseForm):
    class Meta:
        model = Pagina
        fields = ["titulo", "bajada", "slug", "orden", "publicada"]
        help_texts = {
            "slug": (
                "Es la dirección web de la página (se ve como /info/lo-que-pongas-acá/). "
                "Dejalo vacío para que se arme solo a partir del título. Las tarjetas del "
                "inicio enlazan puntualmente a «legislacion» y a «informacion-util»: si les "
                "cambiás el identificador a esas dos páginas, la tarjeta deja de mostrar el enlace."
            ),
        }


class EnlacePaginaForm(BaseForm):
    class Meta:
        model = EnlacePagina
        fields = ["titulo", "descripcion", "grupo", "url", "archivo", "orden", "activo"]
        help_texts = {
            "grupo": "Dejalo vacío si el enlace va suelto arriba de todo.",
        }


#: Los enlaces se cargan en la misma pantalla que la página.
EnlaceFormSet = inlineformset_factory(
    Pagina, EnlacePagina, form=EnlacePaginaForm, extra=3, can_delete=True
)


class ImagenPortadaForm(BaseForm):
    class Meta:
        model = ImagenPortada
        fields = ["imagen", "descripcion", "orden", "activa"]


ImagenPortadaFormSet = inlineformset_factory(
    ConfiguracionSitio, ImagenPortada, form=ImagenPortadaForm, extra=2, can_delete=True
)
