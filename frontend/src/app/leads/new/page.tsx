"use client";

import React from "react";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { AppShell } from "@/components/layout/AppShell";
import { Button, Card, Input, Select, Textarea } from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import { useApp } from "@/lib/auth-context";

const leadSchema = z.object({
  name: z.string().min(2, "Full name is required"),
  email: z.string().email("Enter a valid email").optional().or(z.literal("")),
  phone: z.string().optional(),
  company: z.string().optional(),
  job_title: z.string().optional(),
  company_size: z.string().optional(),
  industry: z.string().optional(),
  website: z.string().optional(),
  location: z.string().optional(),
  lead_source: z.string().optional(),
  budget: z.string().optional(),
  deal_value: z.string().optional(),
  business_requirements: z.string().optional(),
});

type LeadFormValues = z.infer<typeof leadSchema>;

export default function CreateLeadPage() {
  const router = useRouter();
  const { toast } = useApp();
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LeadFormValues>({
    resolver: zodResolver(leadSchema),
    defaultValues: { lead_source: "Manual", industry: "Logistics & Trucking" },
  });

  const onSubmit = async (values: LeadFormValues) => {
    try {
      const payload: any = {
        ...values,
        email: values.email || null,
        company_size: values.company_size ? Number(values.company_size) : null,
        budget: values.budget ? Number(values.budget) : null,
        deal_value: values.deal_value ? Number(values.deal_value) : 0,
      };
      const created = await apiRequest("/api/leads", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      toast(`Lead "${created.name}" created (Score: ${created.score}/100)`, "success");
      router.push(`/leads/${created.id}`);
    } catch (err: any) {
      toast(err.message || "Could not create lead", "error");
    }
  };

  return (
    <AppShell
      title="Create New Lead"
      subtitle="Add a prospect manually and automatically evaluate its explainable AI score"
    >
      <Card className="p-6 max-w-3xl">
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-5">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1">
                Full Name *
              </label>
              <Input {...register("name")} placeholder="John Malone" />
              {errors.name && (
                <p className="text-xs text-rose-400 mt-1">{errors.name.message}</p>
              )}
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1">
                Email Address
              </label>
              <Input {...register("email")} placeholder="john@carrier.com" />
              {errors.email && (
                <p className="text-xs text-rose-400 mt-1">{errors.email.message}</p>
              )}
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1">
                Phone
              </label>
              <Input {...register("phone")} placeholder="+1-555-0142" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1">
                Company
              </label>
              <Input {...register("company")} placeholder="Carrier Logistics LLC" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1">
                Job Title
              </label>
              <Input {...register("job_title")} placeholder="Owner Operator / Fleet Manager" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1">
                Company / Fleet Size
              </label>
              <Input type="number" min={0} {...register("company_size")} placeholder="10" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1">
                Industry
              </label>
              <Input {...register("industry")} placeholder="Logistics & Trucking" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1">
                Location
              </label>
              <Input {...register("location")} placeholder="Dallas, TX" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1">
                Website
              </label>
              <Input {...register("website")} placeholder="https://carrier.com" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1">
                Lead Source
              </label>
              <Select {...register("lead_source")}>
                <option value="Manual">Manual</option>
                <option value="Inbound Web">Inbound Web</option>
                <option value="LinkedIn">LinkedIn</option>
                <option value="Cold Outreach">Cold Outreach</option>
                <option value="Referral">Referral</option>
              </Select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1">
                Budget ($)
              </label>
              <Input type="number" min={0} {...register("budget")} placeholder="5000" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1">
                Estimated Deal Value ($)
              </label>
              <Input type="number" min={0} {...register("deal_value")} placeholder="3600" />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-400 mb-1">
              Business Requirements & Notes
            </label>
            <Textarea
              rows={3}
              {...register("business_requirements")}
              placeholder="Describe fleet lanes, pain points, dispatch needs..."
            />
          </div>

          <div className="flex justify-end gap-3">
            <Button type="button" variant="outline" onClick={() => router.back()}>
              Cancel
            </Button>
            <Button type="submit" loading={isSubmitting}>
              Create & Score Lead
            </Button>
          </div>
        </form>
      </Card>
    </AppShell>
  );
}
