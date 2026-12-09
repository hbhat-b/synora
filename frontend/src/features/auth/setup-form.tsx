"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";

import { Button } from "@/components/ui/button";
import { Notice } from "@/components/ui/feedback";
import { Field, Input } from "@/components/ui/input";
import { setupSchema, useCreateOwner, type SetupValues } from "@/features/auth/api";
import { ApiError } from "@/lib/api/client";
import { useHydrated } from "@/lib/use-hydrated";

const FIELDS: { name: keyof SetupValues; label: string; type: string; autoComplete: string }[] = [
  { name: "display_name", label: "Your name", type: "text", autoComplete: "name" },
  { name: "workspace_name", label: "Workspace name", type: "text", autoComplete: "organization" },
  { name: "email", label: "Email", type: "email", autoComplete: "email" },
  { name: "password", label: "Password", type: "password", autoComplete: "new-password" },
  { name: "confirm", label: "Confirm password", type: "password", autoComplete: "new-password" },
];

export function SetupForm() {
  const router = useRouter();
  const createOwner = useCreateOwner();
  const form = useForm<SetupValues>({
    resolver: zodResolver(setupSchema),
    defaultValues: { display_name: "", workspace_name: "", email: "", password: "", confirm: "" },
  });
  const errors = form.formState.errors;
  const hydrated = useHydrated();

  const onSubmit = form.handleSubmit((values) => {
    createOwner.mutate(values, { onSuccess: () => router.replace("/dashboard") });
  });

  const failure =
    createOwner.error instanceof ApiError
      ? createOwner.error.message
      : createOwner.error
        ? "Account setup failed"
        : null;

  return (
    <form method="post" onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
      {failure ? <Notice tone="danger">{failure}</Notice> : null}
      {FIELDS.map((field) => (
        <Field
          key={field.name}
          label={field.label}
          htmlFor={field.name}
          error={errors[field.name]?.message}
          hint={
            field.name === "password"
              ? "At least 12 characters with mixed case and a digit."
              : undefined
          }
        >
          <Input
            id={field.name}
            type={field.type}
            autoComplete={field.autoComplete}
            aria-invalid={Boolean(errors[field.name])}
            {...form.register(field.name)}
          />
        </Field>
      ))}
      <Button
        type="submit"
        size="lg"
        loading={createOwner.isPending}
        disabled={!hydrated}
        className="mt-2"
      >
        Create owner account
      </Button>
    </form>
  );
}
