"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useRouter, useSearchParams } from "next/navigation";
import { useForm } from "react-hook-form";

import { Button } from "@/components/ui/button";
import { Notice } from "@/components/ui/feedback";
import { Field, Input } from "@/components/ui/input";
import { signInSchema, useSignIn, type SignInValues } from "@/features/auth/api";
import { ApiError } from "@/lib/api/client";
import { useHydrated } from "@/lib/use-hydrated";

function safeNext(value: string | null): string {
  return value && value.startsWith("/") && !value.startsWith("//") ? value : "/dashboard";
}

export function SignInForm() {
  const router = useRouter();
  const params = useSearchParams();
  const signIn = useSignIn();
  const form = useForm<SignInValues>({
    resolver: zodResolver(signInSchema),
    defaultValues: { email: "", password: "" },
  });
  const errors = form.formState.errors;
  const hydrated = useHydrated();

  const onSubmit = form.handleSubmit((values) => {
    signIn.mutate(values, { onSuccess: () => router.replace(safeNext(params.get("next"))) });
  });

  const failure =
    signIn.error instanceof ApiError
      ? signIn.error.message
      : signIn.error
        ? "Sign-in failed"
        : null;

  return (
    <form method="post" onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
      {failure ? <Notice tone="danger">{failure}</Notice> : null}
      <Field label="Email" htmlFor="email" error={errors.email?.message}>
        <Input
          id="email"
          type="email"
          autoComplete="email"
          aria-invalid={Boolean(errors.email)}
          {...form.register("email")}
        />
      </Field>
      <Field label="Password" htmlFor="password" error={errors.password?.message}>
        <Input
          id="password"
          type="password"
          autoComplete="current-password"
          aria-invalid={Boolean(errors.password)}
          {...form.register("password")}
        />
      </Field>
      <Button
        type="submit"
        size="lg"
        loading={signIn.isPending}
        disabled={!hydrated}
        className="mt-2"
      >
        Sign in
      </Button>
    </form>
  );
}
